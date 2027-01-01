# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private local mission journal. The host authenticates roles and meters steps."""

from __future__ import annotations

import json
import re
import sqlite3
from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any, Callable, Dict
from uuid import uuid4

from ._journal import Journal, _uid
from ._mission_worker import QUOTES

__all__ = ["HarnessWorkspace", "WorkspaceConflict"]

_Record = Dict[str, Any]
_SCHEMA = """
CREATE TABLE IF NOT EXISTS definitions (
    name TEXT NOT NULL, version INTEGER NOT NULL CHECK(version > 0),
    config TEXT NOT NULL, PRIMARY KEY(name, version)
);
CREATE TABLE IF NOT EXISTS missions (
    id TEXT PRIMARY KEY NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS intents (
    key TEXT PRIMARY KEY NOT NULL, request TEXT NOT NULL,
    selected TEXT REFERENCES missions(id)
);
CREATE TABLE IF NOT EXISTS clock (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    revision INTEGER NOT NULL CHECK(revision>=0)
);
INSERT OR IGNORE INTO clock VALUES(1,0);
"""
_FIELDS = {
    "save": {"config"},
    "submit": {"name", "version", "goal"},
    "step": {"id"},
    "pause": {"id"},
    "resume": {"id"},
    "cancel": {"id"},
    "branch": {"id", "goal"},
    "decide": {"id", "approved"},
    "authorize": {"id", "approved"},
}
_LIMITS = {
    "maxDays": (1, 30),
    "maxCost": (1, 100000),
    "workers": (1, 3),
    "tokenLimit": (1, 100000),
    "contextBytes": (128, 4096),
    "maxSteps": (1, 20),
}
_KEY = re.compile(
    r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}"
)


class WorkspaceConflict(RuntimeError):
    """Stale state, exhausted capacity or an intent key bound to another command."""


def _integer(value: int, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside allowed range")


def _string(value: str, limit: int) -> None:
    if type(value) is not str or len(value) > limit or len(value.encode()) > limit:
        raise ValueError("invalid text")


def _name(value: str) -> None:
    if type(value) is not str or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,39}", value):
        raise ValueError("invalid name")


def _config(config: _Record) -> None:
    if (
        type(config) is not dict
        or set(config) - {"reviewTools", "quotes"}
        != set(_LIMITS) | {"name", "strategy", "dataset", "tools"}
        or type(config.get("reviewTools", False)) is not bool
        or config["strategy"] not in ("balanced", "lowest_cost", "fastest")
        or config["dataset"] not in ("standard", "missing_quote", "custom")
        or type(config["tools"]) is not bool
    ):
        raise ValueError("invalid configuration")
    if config["dataset"] == "custom":
        quotes = config.get("quotes")
        if type(quotes) is not dict or quotes.keys() != QUOTES.keys():
            raise ValueError("expected all three synthetic quotes")
        for quote in quotes.values():
            if type(quote) is not list or len(quote) != 2:
                raise ValueError("expected price and delivery days")
            _integer(quote[0], 1, 100000)
            _integer(quote[1], 1, 30)
    elif "quotes" in config:
        raise ValueError("quotes require the custom dataset")
    _name(config["name"])
    for field, bounds in _LIMITS.items():
        _integer(config[field], *bounds)


def _parse(role: str, body: _Record) -> str:
    if role not in ("author", "reviewer"):
        raise PermissionError("unknown role")
    if not body:
        return "read"
    op = body.get("op")
    if op == "replay" and set(body) == {"op", "id"}:
        _uid(body["id"])
        return "replay"
    if (
        type(op) is not str
        or op not in _FIELDS
        or set(body) != _FIELDS[op] | {"op", "revision", "key"}
    ):
        raise ValueError("invalid command")
    if (role == "reviewer") != (op in ("decide", "authorize")):
        raise PermissionError("role cannot perform this action")
    _integer(body["revision"], 0, 2**53 - 1)
    if type(body["key"]) is not str or not _KEY.fullmatch(body["key"]):
        raise ValueError("expected a UUIDv4 key")
    if "id" in body:
        _uid(body["id"])
    if "goal" in body:
        goal = body["goal"]
        _string(goal, 512)
        if not goal.strip() or any(
            not c.isprintable() and c not in "\n\r\t" for c in goal
        ):
            raise ValueError("expected a plain text goal")
    if op == "save":
        _config(body["config"])
    if op == "submit":
        _name(body["name"])
        _integer(body["version"], 1, 128)
    if op in ("decide", "authorize") and type(body["approved"]) is not bool:
        raise ValueError("expected approval boolean")
    return op


def _project(work: _Record, visible: bool) -> _Record:
    if work == {}:
        return dict(plan=[], checks=[], summary="", files={})
    _string(work["summary"], 1024)
    plan, checks, files = work["plan"], work["checks"], work["files"]
    for items in (plan, checks):
        if type(items) is not list or len(items) > 32:
            raise ValueError("invalid work list")
        for item in items:
            _string(item["name"], 256)
    if any(p["status"] not in ("pending", "done", "failed") for p in plan):
        raise ValueError("invalid plan")
    if any(type(c["passed"]) is not bool for c in checks):
        raise ValueError("invalid checks")
    if type(files) is not dict or len(files) > 32:
        raise ValueError("invalid files")
    for path, content in files.items():
        _string(path, 128)
        if not re.fullmatch(r"[A-Za-z0-9._/-]+", path) or any(
            part in ("", ".", "..") for part in path.split("/")
        ):
            raise ValueError("invalid virtual path")
        _string(content, 32768)
    return dict(
        summary=work["summary"],
        files=files if visible else {},
        plan=[dict(name=p["name"], status=p["status"]) for p in plan],
        checks=[dict(name=c["name"], passed=c["passed"]) for c in checks],
    )


def _status(run: _Record, status: str) -> None:
    run["status"] = status
    message = {
        "completed": "Independently approved. Report available in this lab.",
        "denied": "Request denied. No files released.",
        "cancelled": "Run cancelled. No further work will be dispatched.",
        "held": "Turn outcome uncertain. Automatic retry is blocked.",
    }.get(status)
    if message and run["work"]:
        run["work"]["summary"] = message
    run["events"].append(dict(kind="status", message=status, turn=run["turns"]))


def _advance(run: _Record) -> _Record:
    from ._mission import advance

    return advance(run)


def _outcome(run: _Record) -> _Record:
    result = _advance(deepcopy(run))
    status, work, events = result["status"], result["work"], result["events"]
    if (
        status not in ("queued", "failed", "review", "permission")
        or type(work) is not dict
    ):
        raise ValueError("invalid outcome")
    if type(events) is not list or len(events) > 32:
        raise ValueError("invalid events")
    _integer(result["tokens"], 0, run["config"]["tokenLimit"] - run["spent"])
    _project(work, True)
    if status == "permission" and not (
        run["config"]["tools"] and run["config"].get("reviewTools")
    ):
        raise ValueError("invalid tool checkpoint")
    if status == "review" and (
        not work["plan"]
        or any(item["status"] != "done" for item in work["plan"])
        or not work["files"]
        or not work["checks"]
        or not all(c["passed"] for c in work["checks"])
    ):
        raise ValueError("unchecked result")
    if len(json.dumps(work, allow_nan=False)) > 131072:
        raise ValueError("oversize work")
    run["turns"] += 1
    run["spent"] += result["tokens"]
    run["work"] = work
    for event in events:
        _string(event["kind"], 64)
        _string(event["message"], 1024)
        run["events"].append(
            dict(kind=event["kind"], message=event["message"], turn=run["turns"])
        )
    if status == "queued" and (
        run["turns"] >= run["config"]["maxSteps"]
        or run["spent"] >= run["config"]["tokenLimit"]
    ):
        status = "failed"
    _status(run, status)
    if len(json.dumps(run)) > 262144:
        raise ValueError("oversize run")
    return run


def _get(db: sqlite3.Connection, uid: str) -> _Record:
    row = db.execute("SELECT body FROM missions WHERE id=?", (uid,)).fetchone()
    if not row:
        raise ValueError("unknown run")
    run: _Record = json.loads(row[0])
    return run


def _revision(db: sqlite3.Connection) -> int:
    return int(db.execute("SELECT revision FROM clock").fetchone()[0])


def _apply(db: sqlite3.Connection, body: _Record) -> str:
    op = body["op"]
    if op == "save":
        config = body["config"]
        if db.execute("SELECT count(*) FROM definitions").fetchone()[0] >= 128:
            raise WorkspaceConflict("configuration limit reached")
        version = (
            1
            + db.execute(
                "SELECT count(*) FROM definitions WHERE name=?", (config["name"],)
            ).fetchone()[0]
        )
        db.execute(
            "INSERT INTO definitions VALUES(?,?,?)",
            (config["name"], version, json.dumps(dict(config, version=version))),
        )
        return ""
    if op in ("submit", "branch"):
        if db.execute("SELECT count(*) FROM missions").fetchone()[0] >= 256:
            raise WorkspaceConflict("run limit reached")
        if op == "submit":
            row = db.execute(
                "SELECT config FROM definitions WHERE name=? AND version=?",
                (body["name"], body["version"]),
            ).fetchone()
            if not row:
                raise ValueError("unknown definition")
            config = json.loads(row[0])
        else:
            parent = _get(db, body["id"])
            if parent["status"] != "completed":
                raise WorkspaceConflict("branch requires approval")
            config = parent["config"]
        uid = uuid4().hex
        run: _Record = dict(
            id=uid,
            parent=body.get("id", ""),
            goal=body["goal"],
            config=config,
            spent=0,
            turns=0,
            events=[],
            work={},
        )
        _status(run, "queued")
        db.execute("INSERT INTO missions VALUES(?,?)", (uid, json.dumps(run)))
        return uid
    uid = str(body["id"])
    run = _get(db, uid)
    allowed = {
        "pause": ("queued",),
        "resume": ("paused",),
        "cancel": ("paused", "queued", "review", "permission"),
        "authorize": ("permission",),
        "decide": ("review",),
        "step": ("queued",),
    }
    if run["status"] not in allowed[op]:
        raise WorkspaceConflict("command unavailable in current state")
    target = {
        "pause": "paused",
        "resume": "queued",
        "cancel": "cancelled",
        "decide": "completed" if body.get("approved") else "denied",
        "step": "running",
        "authorize": "queued" if body.get("approved") else "denied",
    }
    if op == "authorize":
        if body["approved"]:
            run["work"]["archiveGrant"] = True
            run["work"]["summary"] = "Lookup approved. The author can continue."
        decision = "allowed" if body["approved"] else "denied"
        run["events"].append(
            dict(
                kind="permission",
                turn=run["turns"],
                message=f"Reviewer {decision} archive.quote for Beacon.",
            )
        )
    if op == "step":
        run["claim"] = uuid4().hex
    if len(run["events"]) >= 1024 and op == "pause":
        raise WorkspaceConflict("control limit reached")
    _status(run, target[op])
    db.execute("UPDATE missions SET body=? WHERE id=?", (json.dumps(run), uid))
    return uid


class HarnessWorkspace:
    """Thread-safe for one trusted local host per private POSIX journal.

    A claim outliving its owner is projected as held and cannot be reissued.
    The host serializes shared metering across workspaces.
    """

    def __init__(self, path: Path) -> None:
        self._journal = Journal(path)
        self._active: set[str] = set()
        self._lock = Lock()
        with self._journal._connect() as db:
            db.executescript(_SCHEMA)

    def _snapshot(
        self, db: sqlite3.Connection, role: str, selected: str, units: int = 0
    ) -> _Record:
        runs = [
            json.loads(row[0])
            for row in db.execute(
                "SELECT body FROM missions ORDER BY rowid DESC LIMIT 24"
            )
        ]
        if selected and all(r["id"] != selected for r in runs):
            runs = runs[:23] + [_get(db, selected)]
        for run in runs:
            claim = run.pop("claim", None)
            with self._lock:
                if run["status"] == "running" and claim not in self._active:
                    _status(run, "held")
            # Keep a bounded tail on the wire even after many pause cycles.
            if len(run["events"]) > 128:
                recent = run["events"][-127:]
                run["events"] = [
                    dict(
                        kind="history",
                        message="Earlier events omitted.",
                        turn=recent[0]["turn"],
                    )
                ] + recent
            visible = run["status"] == "completed" or (
                role == "reviewer" and run["status"] == "review"
            )
            run["work"] = _project(run["work"], visible)
        definitions = [
            json.loads(row[0])
            for row in db.execute("SELECT config FROM definitions ORDER BY rowid")
        ]
        return dict(
            revision=_revision(db),
            runs=runs,
            definitions=definitions,
            selected=selected,
            _units=units,
        )

    def request(
        self,
        role: str,
        body: _Record,
        *,
        allow_step: bool = True,
        on_claim: Callable[[], None] | None = None,
    ) -> _Record:
        """Read via {}, replay by ID or issue a revision-fenced UUIDv4 intent.

        Exact retries return current role-filtered state at zero cost.
        A trusted host may charge its budget in on_claim. This runs once after
        claim commit and before dispatch, even if receipt storage later fails.
        Invalid requests raise ValueError, unauthorized roles PermissionError
        and state or budget conflicts WorkspaceConflict.
        """
        # Freeze inputs before authorization and use only the validated copy.
        if type(body) is not dict:
            raise ValueError("expected an object")
        body = body.copy()
        if type(body.get("config")) is dict:
            config = body["config"] = body["config"].copy()
            quotes = config.get("quotes")
            if type(quotes) is dict:
                config["quotes"] = {
                    name: value.copy() if type(value) is list else value
                    for name, value in quotes.copy().items()
                }
        op = _parse(role, body)
        if op in ("read", "replay"):
            with self._journal._connect() as db:
                db.execute("BEGIN")
                return self._snapshot(db, role, body.get("id", ""))
        encoded = json.dumps(body, sort_keys=True)
        claim = ""
        try:
            with self._journal._connect(write=True) as db:
                prior = db.execute(
                    "SELECT request,selected FROM intents WHERE key=?", (body["key"],)
                ).fetchone()
                if prior:
                    if prior[0] != encoded:
                        raise WorkspaceConflict("intent key already used")
                    return self._snapshot(db, role, prior[1] or "")
                if body["revision"] != _revision(db):
                    raise WorkspaceConflict("stale revision")
                if op == "step" and allow_step is not True:
                    raise WorkspaceConflict("work unavailable")
                if db.execute("SELECT count(*) FROM intents").fetchone()[0] >= 16384:
                    raise WorkspaceConflict("intent limit reached")
                uid = _apply(db, body)
                db.execute(
                    "INSERT INTO intents VALUES(?,?,?)",
                    (body["key"], encoded, uid or None),
                )
                db.execute("UPDATE clock SET revision=revision+1")
                if op != "step":
                    return self._snapshot(db, role, uid)
                run = _get(db, uid)
                claim = run.pop("claim")
                with self._lock:
                    self._active.add(claim)
            # No database lock while dispatching. Only a matching receipt
            # can close this claim, even if another workspace opens the file.
            if on_claim is not None:
                on_claim()
            run["status"] = "queued"
            try:
                outcome = _outcome(run)
            except Exception:
                # The process boundary may fail after performing work. Never
                # expose its text, release an answer or authorize a retry.
                outcome = None
            with self._journal._connect(write=True) as db:
                current = _get(db, uid)
                if current.pop("claim", None) != claim:
                    raise WorkspaceConflict("lost claim")
                if outcome is None:
                    _status(current, "held")
                    outcome = current
                db.execute(
                    "UPDATE missions SET body=? WHERE id=?", (json.dumps(outcome), uid)
                )
                db.execute("UPDATE clock SET revision=revision+1")
                return self._snapshot(db, role, uid, 1)
        finally:
            if claim:
                with self._lock:
                    self._active.discard(claim)
