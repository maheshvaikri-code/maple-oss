# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local designer snapshots and content-free Harness inspection (ADR 216)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from itertools import zip_longest
from pathlib import Path
from threading import Lock
from typing import Any, Iterator

from maple._sqlite_schema import schema

from ..autonomy.graph import GraphDefinition
from ..autonomy.guardrails import StagePolicy
from ..durable._guarded import GuardedPlan
from ..durable.db import DurableError
from ..harness.guardrails import _CheckpointTrace, _simulate

__all__ = ["Studio", "DesignerError"]

_FIELDS = {
    "list": set(),
    "get": {"version"},
    "run": {"id"},
    "diff": {"left", "right"},
    "save": {"base", "document"},
    "validate": {"document"},
    "simulate": {"version", "inputs", "outputs", "approve", "fault"},
}
_MAX_VERSIONS = 256
_MAX_RUNS = 1024
_MAX_DECISIONS = 16384


class DesignerError(ValueError):
    """Safe client message. Forbidden requests map to HTTP 403."""

    def __init__(self, message: str, *, forbidden: bool = False) -> None:
        super().__init__(message)
        self.forbidden = forbidden


def _encode(value: Any) -> str:
    return json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"))


def _validate(document: Any) -> GuardedPlan:
    if type(document) is not dict or document.keys() != {
        "graph",
        "policy",
        "effects",
        "positions",
    }:
        raise DesignerError("Supply graph, policy, effects and positions.")
    spec = document["graph"]
    if (
        type(spec) is not dict
        or type(spec.get("nodes")) is not dict
        or not 1 <= len(spec["nodes"]) <= 64
    ):
        raise DesignerError("Define between 1 and 64 nodes.")
    nodes = spec["nodes"]
    if any(type(node) is not dict or "subgraph" in node for node in nodes.values()):
        raise DesignerError("Use flat nodes without subgraphs.")
    try:
        graph = GraphDefinition(_encode(spec))
    except ValueError as exc:
        # The graph parser emits fixed diagnostics for serialized JSON.
        raise DesignerError(f"Check graph: {exc}.") from exc
    positions = document["positions"]
    if (
        type(positions) is not dict
        or not positions.keys() <= nodes.keys()
        or any(
            type(pair) is not list
            or len(pair) != 2
            or any(type(n) is not int or not 0 <= n <= 5000 for n in pair)
            for pair in positions.values()
        )
    ):
        raise DesignerError(
            "Use pairs of integer coordinates from 0 to 5000 for existing nodes."
        )
    effects = document["effects"]
    if (
        type(effects) is not list
        or any(type(name) is not str or name not in nodes for name in effects)
        or len(set(effects)) != len(effects)
    ):
        raise DesignerError("Choose unique effect nodes from this graph.")
    try:
        policy = StagePolicy(_encode(document["policy"]))
    except ValueError as exc:
        raise DesignerError(
            "Check policy revision, unique rule IDs, stages and operands."
        ) from exc
    if policy.tenant != "studio":
        raise DesignerError("Use the studio policy tenant.")
    if not set(spec.get("required_stages", [])) <= set(policy.stages):
        raise DesignerError("Add rules for every required graph stage.")
    if {"fork.start", "branch.start", "join.commit"}.intersection(
        policy.stages
    ) and not any("fork" in n for n in nodes.values()):
        raise DesignerError("Add a fork before binding fork, branch or join stages.")
    schema = dict(
        spec["state"],
        step_count="integer",
        retry_count="integer",
        visit_count="integer",
    )
    for rule in policy.rules:
        if (
            rule.key is not None
            and schema.get(rule.key)
            not in {int: ("integer", "number"), str: ("string",), bool: ("boolean",)}[
                rule.value_type
            ]
        ):
            raise DesignerError(
                "Match condition keys and operands to state types or integer counters."
            )
    try:
        return GuardedPlan(graph, policy, "preview", effects=effects)
    except DurableError as exc:
        raise DesignerError(
            "Check reachability, workflow stages and targets. "
            "Use sequential nodes for effects and node.enter approvals."
        ) from exc


def _changes(left: Any, right: Any, path: str = "") -> Iterator[dict[str, Any]]:
    # Graph and policy keys exclude '/' and '~', and neither schema allows null.
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(left.keys() | right.keys()):
            yield from _changes(left.get(key), right.get(key), f"{path}/{key}")
    elif isinstance(left, list) and isinstance(right, list):
        for i, (before, after) in enumerate(zip_longest(left, right)):
            yield from _changes(before, after, f"{path}/{i}")
    elif type(left) is not type(right) or left != right:
        yield dict(path=path, before=left, after=right)


def _replay(
    plan: GuardedPlan, body: dict[str, Any], *, checkpoints: bool = False
) -> dict[str, Any]:
    decisions: list[dict[str, str]] = []
    lock = Lock()

    def observe(stage: str, effect: str, reason: str) -> None:
        with lock:
            if len(decisions) <= _MAX_DECISIONS:
                decisions.append(dict(stage=stage, effect=effect, reason=reason))

    trace = _CheckpointTrace(plan.graph) if checkpoints else None
    try:
        result = _simulate(
            plan.graph,
            plan.policy,
            body["inputs"],
            body["outputs"],
            approve=body["approve"],
            fault=body["fault"],
            observe=observe,
            trace=trace,
        )
    except ValueError as exc:
        raise DesignerError(
            "Check flat synthetic fixtures, approval flag and simulation fault."
        ) from exc
    if len(decisions) > _MAX_DECISIONS:
        raise DesignerError("Shorten the simulation to fit the decision history.")
    report = dict(asdict(result), decisions=decisions)
    if trace is not None:
        report.update(checkpoints=trace.rows, checkpointsTruncated=trace.truncated)
    return report


def _document(db: sqlite3.Connection, version: int) -> dict[str, Any]:
    row = db.execute("SELECT document FROM versions WHERE id=?", (version,)).fetchone()
    if row is None:
        raise DesignerError("Select a saved version.")
    return dict(json.loads(row[0]))


class Studio:
    """Thread-safe per-file workspace. Each request owns a SQLite connection."""

    _checkpoints = False

    def __init__(self, path: Path) -> None:
        self._path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            schema(
                db,
                """CREATE TABLE IF NOT EXISTS versions(
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL, document TEXT NOT NULL
                )""",
                """CREATE TABLE IF NOT EXISTS runs(
                    id INTEGER PRIMARY KEY,
                    version INTEGER NOT NULL REFERENCES versions(id),
                    status TEXT NOT NULL, report TEXT NOT NULL
                )""",
                create=True,
            )

    def request(self, role: str, body: dict[str, Any]) -> dict[str, Any]:
        """Dispatch one decoded JSON request under a host-authenticated role."""
        op = body.get("op") if type(body) is dict else None
        if (
            role not in ("editor", "auditor")
            or role == "auditor"
            and op in ("save", "simulate", "validate")
        ):
            raise DesignerError("Editor access required.", forbidden=True)
        if (
            type(op) is not str
            or op not in _FIELDS
            or body.keys() - {"op"} != _FIELDS[op]
        ):
            raise DesignerError("Check the operation and required fields.")
        for key in body.keys() & {"id", "version", "left", "right", "base"}:
            minimum = 0 if key == "base" else 1
            if type(body[key]) is not int or not minimum <= body[key] <= 2**63 - 1:
                raise DesignerError("Choose a valid history identifier.")
        try:
            encoded = _encode(body)
            if len(encoded.encode()) > 512 * 1024:
                raise DesignerError("Request exceeds 512 KiB.")
            snapshot = json.loads(encoded)
            if snapshot != body:
                raise DesignerError("Use JSON arrays and string keys.")
            with closing(sqlite3.connect(self._path)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                return self._dispatch(db, role, op, snapshot)
        except DesignerError:
            raise
        except (ValueError, TypeError, RecursionError, OverflowError) as exc:
            raise DesignerError("Supply bounded, valid JSON values.") from exc
        except sqlite3.Error as exc:
            raise DesignerError("Workspace unavailable. Check local storage.") from exc

    def _dispatch(
        self, db: sqlite3.Connection, role: str, op: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        if op == "list":
            db.execute("BEGIN")
            return dict(
                role=role,
                versions=[
                    dict(row)
                    for row in db.execute(
                        "SELECT id,name FROM versions ORDER BY id DESC"
                    )
                ],
                runs=[
                    dict(row)
                    for row in db.execute(
                        "SELECT id,version,status FROM runs ORDER BY id DESC"
                    )
                ],
            )
        if op == "get":
            return dict(
                version=body["version"], document=_document(db, body["version"])
            )
        if op == "diff":
            return dict(
                changes=list(
                    _changes(_document(db, body["left"]), _document(db, body["right"]))
                )
            )
        if op == "run":
            row = db.execute(
                "SELECT report FROM runs WHERE id=?", (body["id"],)
            ).fetchone()
            if row is None:
                raise DesignerError("Select a recorded simulation.")
            return dict(id=body["id"], **json.loads(row[0]))
        if op in ("validate", "save"):
            document = body["document"]
            _validate(document)
            if op == "validate":
                return {"valid": True}
            db.execute("BEGIN IMMEDIATE")
            latest = db.execute("SELECT coalesce(max(id),0) FROM versions").fetchone()[
                0
            ]
            if body["base"] != latest:
                raise DesignerError(
                    "A newer version exists. Load the latest before saving."
                )
            if latest >= _MAX_VERSIONS:
                raise DesignerError("Version history full. Start a new workspace.")
            db.execute(
                "INSERT INTO versions(name,document) VALUES (?,?)",
                (document["graph"]["name"], _encode(document)),
            )
            return {"version": latest + 1}

        version = body["version"]
        plan = _validate(_document(db, version))
        report = dict(
            version=version, **_replay(plan, body, checkpoints=self._checkpoints)
        )
        encoded = _encode(report)
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM runs").fetchone()[0] >= _MAX_RUNS:
            raise DesignerError("Simulation history full. Start a new workspace.")
        row_id = db.execute(
            "INSERT INTO runs(version,status,report) VALUES (?,?,?)",
            (version, report["status"], encoded),
        ).lastrowid
        return dict(id=row_id, **json.loads(encoded))
