"""Offline operations for a single serialized, disposable Studio lab."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from maple.agent_harness import AgentHarness
from maple.agent_harness._lab import ARTICLES
from maple.connect import ConnectorCatalog, ConnectorRelease
from maple.connect.chat import slack
from maple.connect.mcp import discover
from maple.durable import Database
from maple.timetravel import TimeTravel
from maple.timetravel._compare import compare
from maple.timetravel._scenario import DEFAULTS, STAGES, fork, step, validate
from maple.timetravel._store import Journal, _record

_Record = dict[str, Any]
_FIELDS = {
    "replay": set(),
    "branch": {"budget"},
    "compare": set(),
    "team": {"goal"},
    "connectors": set(),
    "backup": set(),
    "restore": set(),
    "readiness": set(),
}


class _Inventory:
    def list_tools(self) -> list[_Record]:
        return [
            {
                "name": "lookup",
                "inputSchema": {
                    "type": "object",
                    "properties": {"item": {"type": "string"}},
                    "required": ["item"],
                    "additionalProperties": False,
                },
            }
        ]

    def call_tool(self, name: str, arguments: dict[str, str]) -> _Record:
        if name != "lookup" or arguments != {"item": "sample"}:
            raise ValueError("Unknown inventory request")
        return {"content": [{"type": "text", "text": "Sample in stock"}]}


def _connectors() -> _Record:
    (lookup,) = discover("lab_inventory", _Inventory(), {"lookup": "Inventory sample"})
    channel = slack(["CLAB"])
    catalog = ConnectorCatalog(
        [ConnectorRelease(op, "1.0.0", "lab", True) for op in (lookup, channel)]
    )
    # Only the local fixture is invoked. Inspect outbound requirements as metadata.
    return {
        "catalog": catalog.search(),
        "mcp": lookup.handler({"item": "sample"}, None)["content"][0]["text"],
        "channel": channel.name,
        "approvalRequired": channel.approval,
        "delivery": "Not attempted",
    }


def _team(root: Path, goal: str) -> _Record:
    with TemporaryDirectory(dir=root) as tmp:
        host = AgentHarness.synthetic(Path(tmp) / "team.sqlite")
        run = host.submit("alice", goal, "exercise")
        for _ in range(2):
            run = host.step("alice", run["id"], run["revision"])
        if run["status"] != "review" or run["reviewer"] is not None:
            raise RuntimeError("Expected independent review")
        return {
            "goal": goal,
            "status": run["status"],
            "spent": run["spent"],
            "steps": run["team"],
            "approved": False,
            "output": run["frames"][-1]["text"],
        }


def _summary(record: _Record) -> _Record:
    state = record["frames"][-1]["state"]
    return {
        "budget": state["budget"],
        "selected": (state["selected"] or {}).get("supplier"),
        "draft": state["draft"],
    }


class Exercises:
    """The launcher supplies private storage and holds the revision lock."""

    def __init__(self, root: Path, *, db: Database | None = None) -> None:
        if os.name != "posix":
            raise ValueError("Expected a private exercise directory")
        root.mkdir(mode=0o700, exist_ok=True)
        info = root.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_mode & 0o077
            or info.st_uid != os.getuid()
        ):
            raise ValueError("Expected a private exercise directory")
        self._root = root
        self._receipts: dict[str, _Record] = {}
        self._digest: bytes | None = None
        self._branch: _Record | None = None
        self._count = 0
        state: _Record = {}
        frames = []
        for stage in STAGES:
            state = step(stage, state, DEFAULTS)
            frames.append(dict(stage=stage, state=state))
        uid = str(uuid4())
        self._travel = None if db is None else TimeTravel(db, "red")
        if db is not None and self._travel is not None:
            self._travel.install()
            self._original = Journal(db, "red").capture(uid, frames, DEFAULTS)
        else:
            self._original = _record(uid, frames, DEFAULTS, None, None)

    def snapshot(self) -> _Record:
        return {
            "checkpoints": list(STAGES),
            "branch": _summary(self._branch) if self._branch else None,
            "receipts": deepcopy(self._receipts),
            "backedUp": self._digest is not None,
            "restored": "restore" in self._receipts,
        }

    def apply(self, op: str, fields: _Record) -> _Record:
        if (
            type(op) is not str
            or type(fields) is not dict
            or fields.keys() != _FIELDS.get(op)
        ):
            raise ValueError("Invalid exercise request")
        if op == "team":
            goal = fields["goal"]
            if type(goal) is not str or goal not in ARTICLES:
                raise ValueError("Choose a listed review goal")
            result = _team(self._root, goal)
        elif op == "connectors":
            result = _connectors()
        elif op == "backup":
            result = self._backup()
        elif op == "restore":
            result = self._restore()
        elif op == "readiness":
            if self._digest is not None:
                self._read_backup()
            result = {
                "python": sys.version_info >= (3, 11),
                "privateStorage": self._root.lstat().st_mode & 0o077 == 0,
                "wordCount": os.access("/usr/bin/wc", os.X_OK),
                "journal": "PostgreSQL" if self._travel else "Memory",
                "restoreVerified": "restore" in self._receipts,
                "deployment": "Blocked pending independent production checks",
            }
        else:
            result = self._investigate(op, fields)
        if op in ("backup", "restore"):
            self._receipts.pop("readiness", None)
        self._receipts[op] = result
        return deepcopy(result)

    def _investigate(self, op: str, fields: _Record) -> _Record:
        original = self._original
        travel = self._travel
        if op == "replay":
            if travel:
                return travel.replay(original["id"], 3)
            return dict(original["frames"][-1])
        if op == "compare":
            if self._branch is None:
                raise ValueError("Create a branch first")
            if travel:
                return travel.compare(original["id"], self._branch["id"])
            return compare("red", original, self._branch)
        if self._count >= 32:
            raise ValueError("Branch capacity reached")
        budget = fields["budget"]
        if (
            type(budget) is not int
            or not 100 <= budget <= 10000
            or budget == DEFAULTS["budget"]
        ):
            raise ValueError("Choose a budget from 100 to 10000 other than 1200")
        uid = str(uuid4())
        if travel:
            self._branch = travel.fork(
                original["id"], original["digest"], 1, fields, uid
            )
        else:
            frames, settings = fork(original["frames"], DEFAULTS, 1, fields)
            self._branch = _record(uid, frames, settings, original, 1)
        self._count += 1
        self._receipts.pop("compare", None)
        return _summary(self._branch)

    def _backup(self) -> _Record:
        # Pin the digest separately. Only synthetic run evidence is copied.
        runs = (
            [self._original] if self._branch is None else [self._original, self._branch]
        )
        data = json.dumps(runs, sort_keys=True).encode()
        with TemporaryDirectory(dir=self._root) as tmp:
            path = Path(tmp) / "copy"
            path.write_bytes(data)
            path.chmod(0o600)
            if path.read_bytes() != data:
                raise ValueError("Backup verification failed")
            path.replace(self._root / "backup.json")
        self._digest = hashlib.sha256(data).digest()
        self._receipts.pop("restore", None)
        return {"runs": len(runs), "bytes": len(data), "verified": True}

    def _read_backup(self) -> bytes:
        if self._digest is None:
            raise ValueError("Create a backup first")
        path = self._root / "backup.json"
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("Invalid backup file")
            with path.open("rb") as stream:
                data = stream.read(65537)
            if len(data) > 65536 or hashlib.sha256(data).digest() != self._digest:
                raise ValueError("Backup integrity check failed")
            return data
        except OSError as exc:
            raise ValueError("Backup unavailable") from exc

    def _restore(self) -> _Record:
        data = self._read_backup()
        try:
            with TemporaryDirectory(dir=self._root) as tmp:
                restored = Path(tmp) / "restored.json"
                restored.write_bytes(data)
                copy = restored.read_bytes()
                if copy != data:
                    raise ValueError("Restored copy verification failed")
                runs = json.loads(copy)
                for run in runs:
                    validate(run["frames"], run["settings"])
                return {
                    "runs": len(runs),
                    "verified": True,
                    "latest": _summary(runs[-1]),
                }
        except OSError as exc:
            raise ValueError("Backup unavailable") from exc
