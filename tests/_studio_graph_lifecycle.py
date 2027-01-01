"""Local disposable Studio releases. Only the PostgreSQL runtime executes runs."""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import re
import secrets
from contextlib import ExitStack
from dataclasses import dataclass, replace
from threading import Lock
from typing import Any

from maple.durable import Database, DurableError
from maple.durable.graph_runtime import (
    Deployment,
    grant_observer,
    install_dispatch,
    serve,
)
from tools._studio_data import StudioData
from tools._studio_ecosystem import Lab
from tools._studio_graph_runtime import _ERRORS, _catalog, _status

_Row = dict[str, Any]
_MAX_RELEASES = 8
_MAX_RUNS = 32
_FIELDS = {
    "overview": set(),
    "catalog": set(),
    "propose": {"version"},
    "decide": {"version", "fingerprint", "approve", "key"},
    "approve": {"runId", "decision", "key"},
    "submit": {"capability", "runId", "inputs"},
    "status": {"capability", "runId"},
}


def _writes(node: _Row, schema: dict[str, str]) -> _Row:
    defaults = {"string": "synthetic", "integer": 1, "number": 1, "boolean": False}
    values = {k: defaults[schema[k]] for k in node.get("writes", [])}
    if "supplier_ok" in values and schema["supplier_ok"] == "boolean":
        values["supplier_ok"] = True
    if "select" in node:
        values[node["select"]] = next(iter(node["routes"]))
    return values


def _worker(
    db: Database,
    document: _Row,
    workspace: str,
    version: int,
    implementation: str,
    stop: Any,
) -> None:
    item = Deployment(document, workspace, f"v{version}", implementation)
    graph = document["graph"]

    def handler(node: _Row) -> Any:
        values = _writes(node, graph["state"])
        return lambda ctx: values.copy()

    serve(
        db,
        item,
        f"studio-graph-{version}",
        {k: handler(v) for k, v in graph["nodes"].items()},
        stop,
        interval=0.2,
    )


@dataclass
class _Release:
    item: Deployment
    document: _Row
    simulation: int
    state: str = "pending"


class Lifecycle:
    """One private cluster per environment. Serialize releases and admission.

    Only acquire the lab meter lock inside the lifecycle lock. Graph history
    operations take the meter lock themselves. Runs live solely in PostgreSQL.
    """

    def __init__(
        self,
        owner: Database,
        stack: ExitStack,
        tenant: str,
        workspace: str,
        environment: str,
        approval_key: str,
    ) -> None:
        if (
            environment not in ("development", "staging")
            or not owner.unix_sock
            or owner.host
            or owner.database != "workflows"
            or not approval_key
            or not approval_key.isascii()
        ):
            raise ValueError("Expected a private lab and independent approval key")
        self._owner = owner
        self._scope = (tenant, workspace)
        self._environment = environment
        self._key = approval_key
        self._stack = stack.enter_context(ExitStack())
        self._lock = Lock()
        self._releases: dict[int, _Release] = {}
        self._approved: dict[str, Deployment] = {}
        self._sender = replace(owner, user="graph_sender")
        self._reader = replace(owner, user="graph_reader")
        self._approver = replace(owner, user="graph_approver")
        install_dispatch(owner)
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE graph_sender LOGIN")
            cur.execute("CREATE ROLE graph_reader LOGIN")
            cur.execute("CREATE ROLE graph_approver LOGIN")
            cur.execute("CREATE ROLE graph_worker LOGIN")
            cur.execute(
                "GRANT SELECT(workspace,cap,rid,submitter,request_id) "
                "ON maple_v1.guard_runs TO graph_reader"
            )
        owner.grant(self._sender.user, workspace, "submitter")
        owner.grant(self._approver.user, workspace, "approver")

    def request(self, source: StudioData, body: _Row) -> _Row:
        """Dispatch an exact command from a project-scoped Studio session."""
        lab = getattr(getattr(source, "lab_graph", None), "__self__", None)
        role = source.role
        runtime = source._runtime
        if (
            role not in ("author", "reviewer")
            or not isinstance(lab, Lab)
            or (source._tenant, source._workspace) != self._scope
            or lab.scope != self._scope
            or runtime.unix_sock != self._owner.unix_sock
            or runtime.database != self._owner.database
        ):
            raise PermissionError
        op = body.get("op") if type(body) is dict else None
        if (
            type(op) is not str
            or op not in _FIELDS
            or body.keys() - {"op"} != _FIELDS[op]
        ):
            return dict(error="Check the graph operation and fields.")
        if op in ("propose", "submit") and role != "author":
            raise PermissionError
        if op in ("approve", "decide"):
            if role != "reviewer":
                raise PermissionError
            key = body["key"]
            if (
                type(key) is not str
                or not key.isascii()
                or not secrets.compare_digest(self._key, key)
            ):
                return dict(error="Check the graph approval key.")
        if "version" in body and (
            type(body["version"]) is not int or not 1 <= body["version"] <= 2**63 - 1
        ):
            return dict(error="Select a saved version.")
        if "runId" in body and (
            type(body["runId"]) is not str
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", body["runId"])
        ):
            return dict(error=_ERRORS["INVALID_REQUEST"])
        try:
            with self._lock:
                return self._dispatch(lab, role, op, body)
        except DurableError as exc:
            if exc.code == "FORBIDDEN":
                raise PermissionError from exc
            if exc.code == "BUDGET":
                return dict(
                    error="Work paused or budget exhausted. Check the project budget."
                )
            if exc.code == "RUN_LIMIT":
                return dict(error="Run history full. Start a new lab.")
            return dict(
                error=_ERRORS.get(
                    exc.code, "Refresh the queue and check the run ID before retrying."
                )
            )

    def _dispatch(self, lab: Lab, role: str, op: str, body: _Row) -> _Row:
        author = role == "author"
        if op == "catalog":
            return dict(
                canSubmit=author,
                deployments=[_catalog(i) for i in self._approved.values()],
            )
        if op == "propose":
            problem = self._propose(lab, body["version"])
            if problem:
                return dict(error=problem)
        if op == "decide":
            version = body["version"]
            release = self._releases.get(version)
            if (
                not release
                or release.state != "pending"
                or body["fingerprint"] != release.item.plan.fingerprint
                or type(body["approve"]) is not bool
            ):
                return dict(error="Refresh and select a pending release.")
            if body["approve"]:
                self._install(version, release)
            release.state = "approved" if body["approve"] else "rejected"
        if op in ("submit", "status"):
            cap = body["capability"]
            if type(cap) is not str or cap not in self._approved:
                return dict(error="Choose a registered version.")
            item = self._approved[cap]
            rid = body["runId"]
            if op == "submit":
                self._submit(lab, item, rid, body["inputs"])
            data = self._reader.call(
                "graph_progress", item.workspace, cap, item.plan.fingerprint, rid
            )
            return _status(item, data, rid)
        if op == "approve":
            rid = body["runId"]
            decision = body["decision"]
            cap = self._index().get(rid)
            if (
                not cap
                or type(decision) is not str
                or not re.fullmatch("[a-f0-9-]{36}", decision)
            ):
                return dict(error="Refresh and select a pending approval.")
            self._approved[cap].plan.approve(self._approver, rid, decision)
        return dict(
            canSubmit=author,
            runs=self._runs(author),
            releases=[
                dict(
                    version=v,
                    name=r.document["graph"]["name"],
                    capability=r.item.capability,
                    simulation=r.simulation,
                    state=r.state,
                    fingerprint=r.item.plan.fingerprint,
                )
                for v, r in reversed(self._releases.items())
            ],
        )

    def _propose(self, lab: Lab, version: int) -> str | None:
        if version in self._releases:
            return None
        if len(self._releases) >= _MAX_RELEASES:
            return "Release history full. Start a new lab."
        history = lab.graph_request(*self._scope, "author", dict(op="list"))
        simulation = next(
            (
                run["id"]
                for run in history.get("runs", [])
                if run["version"] == version
                and run["status"] in ("completed", "interrupted")
            ),
            None,
        )
        if simulation is None:
            return "Simulate this saved version before requesting review."
        doc = lab.graph_request(
            *self._scope, "author", dict(op="get", version=version)
        ).get("document")
        if not doc or doc["graph"].get("max_steps", 100) > 256:
            return "Choose a saved graph with at most 256 steps."
        # Include the original route order, positions and simulation in the pin.
        evidence = json.dumps(
            [self._scope, self._environment, version, simulation, doc]
        ).encode()
        implementation = "offline-v1-" + hashlib.sha256(evidence).hexdigest()
        item = Deployment(doc, self._scope[1], f"v{version}", implementation)
        self._releases[version] = _Release(item, doc, simulation)
        return None

    def _install(self, version: int, release: _Release) -> None:
        item = release.item
        item.define(self._owner)
        grant_observer(self._owner, self._reader.user, item)
        self._owner.grant("graph_worker", item.workspace, "worker", item.capability)
        ctx = multiprocessing.get_context("spawn")
        stop = ctx.Event()
        db = replace(self._owner, user="graph_worker")
        worker = ctx.Process(
            target=_worker,
            args=(
                db,
                release.document,
                item.workspace,
                version,
                item.implementation,
                stop,
            ),
        )
        worker.start()

        def shutdown() -> None:
            stop.set()
            worker.join(12)
            if worker.is_alive():
                worker.kill()
                worker.join()
            if worker.exitcode:
                raise RuntimeError("Graph worker failed")

        self._stack.callback(shutdown)
        self._approved[item.capability] = item

    def _index(self) -> dict[str, str]:
        if not self._approved:
            return {}
        with self._reader._transaction() as cur:
            cur.execute(
                "SELECT rid,cap FROM maple_v1.guard_runs WHERE workspace=%s "
                "AND submitter=%s AND cap=ANY(%s::text[]) LIMIT %s",
                (self._scope[1], self._sender.user, list(self._approved), _MAX_RUNS),
            )
            return dict(cur.fetchall())

    def _submit(self, lab: Lab, item: Deployment, rid: str, inputs: _Row) -> None:
        runs = self._index()
        if rid in runs:
            item.plan.submit(self._sender, rid, inputs)
            return
        with lab._lock:
            if len(runs) >= _MAX_RUNS:
                raise DurableError("RUN_LIMIT")
            if lab._paused or lab._count >= lab._quota:
                raise DurableError("BUDGET")
            try:
                item.plan.submit(self._sender, rid, inputs)
            except DurableError as exc:
                # Reserve on an ambiguous commit; retries find the durable ID.
                if exc.code in ("COMMIT_UNCONFIRMED", "DATABASE_ERROR"):
                    lab._count += 1
                raise
            lab._count += 1

    def _runs(self, author: bool) -> list[_Row]:
        if not self._approved:
            return []
        with self._reader._transaction() as cur:
            cur.execute(
                """
                SELECT r.rid,r.cap,r.request_id,
                       maple_v1.graph_progress(r.workspace,r.cap,p.pin,r.rid)
                  FROM maple_v1.guard_runs r
                  JOIN unnest(%s::text[],%s::text[]) p(cap,pin) ON r.cap=p.cap
                 WHERE r.workspace=%s AND r.submitter=%s
                 ORDER BY r.rid LIMIT %s
            """,
                (
                    list(self._approved),
                    [item.plan.fingerprint for item in self._approved.values()],
                    self._scope[1],
                    self._sender.user,
                    _MAX_RUNS,
                ),
            )
            rows = cur.fetchall()
        result = []
        for rid, cap, decision, data in rows:
            row = _status(self._approved[cap], data, rid)
            row["decision"] = (
                decision if not author and row["state"] == "awaiting_approval" else None
            )
            result.append(row)
        return sorted(result, key=lambda r: r["events"][-1]["seq"], reverse=True)
