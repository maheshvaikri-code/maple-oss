"""Scoped offline workflow definitions and session-only releases (ADR 286)."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import datetime, timezone
from time import time
from typing import Any
from uuid import uuid4

from maple._http_contract import decode_object
from maple.durable import DurableError
from tools._studio_directory import Conflict
from tools._studio_graph_home import Home, _digest
from tools._studio_workflow_plan import _identifier, execute, validate

_Row = dict[str, Any]
_FIELDS = {
    "list": "",
    "preview": "plan value",
    "replay": "runId",
    "save": "id revision label draft plan",
    "archive": "id revision",
    "unarchive": "id revision",
    "propose": "id revision version",
    "decide": "id revision approve",
    "deactivate": "id revision",
    "run": "id revision value kind event nonce",
}
_MAX_ITEMS = 32
_MAX_VERSIONS = 64
_MAX_DEFINITION_BYTES = 2 * 1024 * 1024
_MAX_NONCES = 4096
_MAX_RUNS = 32
_MAX_AUDIT = 128


def _check_command(role: str, body: _Row) -> str:
    action = body.get("action")
    if not isinstance(action, str) or action not in _FIELDS:
        raise ValueError("Unknown workflow action.")
    if role not in ("author", "reviewer") or (
        action not in ("list", "replay")
        and (role == "reviewer") != (action == "decide")
    ):
        raise DurableError("FORBIDDEN")
    if body.get("op") != "workflow" or body.keys() - {"op", "action"} != set(
        _FIELDS[action].split()
    ):
        raise ValueError("Check the workflow fields.")
    for name in ("revision", "version"):
        if name in body and type(body[name]) is not int:
            raise ValueError("Expected an integer.")
    for name in ("id", "runId"):
        if name in body and not isinstance(body[name], str):
            raise ValueError("Expected a workflow identifier.")
    if action == "decide" and type(body["approve"]) is not bool:
        raise ValueError("Choose approve or reject.")
    if action == "run" and (
        not _identifier(body["nonce"])
        or body["kind"] not in ("manual", "event", "schedule")
        or not isinstance(body["event"], str)
        or len(body["event"]) > 63
    ):
        raise ValueError("Check trigger and nonce.")
    return action


def _definition(draft: _Row, plan: _Row | None) -> None:
    if (
        not isinstance(draft, dict)
        or set(draft) != {"name", "steps", "budget"}
        or not isinstance(draft["steps"], list)
        or len(draft["steps"]) > 64
        or not all(
            isinstance(s, str) and len(s) <= 63 and s.isprintable()
            for s in [draft["name"], draft["budget"], *draft["steps"]]
        )
    ):
        raise ValueError("Check draft fields and lengths.")
    if plan is not None:
        validate(plan)
        if draft["name"] != plan["name"] or draft["steps"] != [
            s["name"] for s in plan["steps"]
        ]:
            raise ValueError("Plan and draft must match.")


def _restore(state: _Row) -> dict[str, _Row]:
    items: dict[str, _Row] = {}
    labels: set[str] = set()
    if len(state) > _MAX_ITEMS or len(json.dumps(state)) > _MAX_DEFINITION_BYTES:
        raise ValueError("Oversized workflow library.")
    for ident, raw in state.items():
        if not re.fullmatch("[a-f0-9]{32}", ident) or not isinstance(raw, str):
            raise ValueError("Invalid workflow record.")
        item = decode_object(raw.encode(), max_depth=8)
        if (
            set(item) != {"id", "label", "revision", "versions", "archived"}
            or item["id"] != ident
            or not _identifier(item["label"])
            or item["label"] in labels
            or type(item["archived"]) is not bool
            or type(item["revision"]) is not int
            or not isinstance(item["versions"], list)
            or not 1 <= len(item["versions"]) <= min(_MAX_VERSIONS, item["revision"])
        ):
            raise ValueError("Invalid workflow metadata.")
        for version in item["versions"]:
            if (
                not isinstance(version, dict)
                or set(version) != {"at", "draft", "plan"}
                or not isinstance(version["at"], str)
            ):
                raise ValueError("Invalid workflow version.")
            datetime.fromisoformat(version["at"])
            _definition(version["draft"], version["plan"])
        labels.add(item["label"])
        items[ident] = item
    return items


class Library:
    """One per scope. Submissions authenticates decisions and serializes requests."""

    def __init__(
        self, home: Home, tenant: str, workspace: str, environment: str
    ) -> None:
        if environment not in ("development", "staging") or not tenant or not workspace:
            raise DurableError("FORBIDDEN")
        self._persistent = home.persistent
        self._store = home._store(
            _digest({"workflows": [tenant, workspace, environment]})
        )
        self._state = self._store.load()
        self._items = _restore(self._state)
        self._pins: dict[str, _Row] = {}
        self._policy: str | None = None
        self._submitted: dict[str, set[int]] = {}
        self._runs: list[_Row] = []
        self._audit: list[_Row] = []
        self._nonces: set[str] = set()

    def request(self, role: str, body: _Row, policy: str) -> _Row:
        """Return a detached role-filtered snapshot. Stale writes raise Conflict."""
        action = _check_command(role, body)
        if not isinstance(policy, str) or not policy:
            raise ValueError("Missing policy.")
        self._store.check()
        if self._state != self._store.load():
            raise Conflict()
        if policy != self._policy:
            self._pins.clear()
            self._policy = policy
        now = int(time())
        extra: _Row = {}
        if action == "preview":
            extra["result"] = execute(body["plan"], body["value"])
        elif action == "replay":
            run = next((r for r in self._runs if r["id"] == body["runId"]), None)
            if not run:
                raise Conflict()
            extra["result"] = {k: run[k] for k in ("status", "output", "trace")}
        elif action != "list":
            self._change(role, action, body, now)
        return self._snapshot(role, now, extra)

    def _snapshot(self, role: str, now: int, extra: _Row) -> _Row:
        items = []
        audit = self._audit
        if role == "reviewer":
            audit = [
                row
                for row in audit
                if row["action"] not in ("save", "archive", "unarchive")
            ]
        for ident, item in self._items.items():
            pins = self._pins.get(ident, {})
            versions = item["versions"]
            if role == "reviewer":
                visible = self._submitted.get(ident)
                if not visible:
                    continue
                versions = [
                    v if n in visible else None for n, v in enumerate(versions, 1)
                ]
            items.append(
                dict(
                    item,
                    versions=versions,
                    active=pins.get("active"),
                    pending=pins.get("pending"),
                    due=pins.get("due"),
                )
            )
        return deepcopy(
            dict(
                persistent=self._persistent,
                items=items,
                audit=audit,
                runs=self._runs,
                now=now,
                **extra,
            )
        )

    def _change(self, role: str, action: str, b: _Row, now: int) -> None:
        at = datetime.fromtimestamp(now, timezone.utc).isoformat()
        if action == "save" and not _identifier(b["label"]):
            raise ValueError("Use an identifier for the workflow label.")
        if action == "save" and b["id"] == "":
            if len(self._items) >= _MAX_ITEMS or any(
                i["label"] == b["label"] for i in self._items.values()
            ):
                raise Conflict()
            item = dict(
                id=uuid4().hex,
                label=b["label"],
                revision=0,
                archived=False,
                versions=[],
            )
        else:
            if b["id"] not in self._items:
                raise Conflict()
            item = self._items[b["id"]].copy()
        if b["revision"] != item["revision"] or item["archived"] != (
            action == "unarchive"
        ):
            raise Conflict()
        ident = item["id"]
        pins = self._pins.get(ident, {}).copy()
        active, pending = pins.get("active"), pins.get("pending")
        versions = item["versions"]
        version = len(versions)
        run = None
        if action == "save":
            if item["label"] != b["label"] or len(versions) >= _MAX_VERSIONS:
                raise Conflict()
            _definition(b["draft"], b["plan"])
            entry = deepcopy(dict(at=at, draft=b["draft"], plan=b["plan"]))
            item["versions"] = [*versions, entry]
            version += 1
        elif action in ("archive", "unarchive"):
            if active or pending:
                raise Conflict()
            item["archived"] = action == "archive"
        elif action == "propose":
            version = b["version"]
            if (
                pending
                or not 1 <= version <= len(versions)
                or not versions[version - 1]["plan"]
            ):
                raise Conflict()
            pins["pending"] = version
        elif action == "decide":
            if not pending:
                raise Conflict()
            version = pending
            pins.pop("pending")
            action = "approve" if b["approve"] else "reject"
            if b["approve"]:
                plan = versions[version - 1]["plan"]
                pins.update(
                    active=version,
                    due=(
                        now + plan["interval"]
                        if plan["trigger"] == "schedule"
                        else None
                    ),
                )
        elif action == "deactivate":
            if pending or not active:
                raise Conflict()
            version = active
            pins.clear()
        elif action == "run":
            if not active:
                raise Conflict()
            version = active
            plan = versions[version - 1]["plan"]
            result = self._execute(b, plan, pins, now)
            run = dict(
                id=uuid4().hex,
                label=item["label"],
                version=version,
                at=at,
                kind=b["kind"],
                **result,
            )

        # Publish no release, evidence or nonce until the revision is durable.
        item["revision"] += 1
        state = {**self._state, ident: json.dumps(item, separators=(",", ":"))}
        if len(json.dumps(state)) > _MAX_DEFINITION_BYTES:
            raise Conflict()
        self._store.save(state)
        self._state = state
        self._items[ident] = item
        self._pins[ident] = pins
        if action == "propose":
            self._submitted.setdefault(ident, set()).add(version)
        if run:
            self._nonces.add(b["nonce"])
            self._runs = [run, *self._runs[: _MAX_RUNS - 1]]
        row = dict(
            at=at, role=role, action=action, label=item["label"], version=version
        )
        self._audit = [row, *self._audit[: _MAX_AUDIT - 1]]

    def _execute(self, b: _Row, plan: _Row, pins: _Row, now: int) -> _Row:
        if len(self._nonces) >= _MAX_NONCES or b["nonce"] in self._nonces:
            raise Conflict()
        kind = b["kind"]
        if kind != "manual" and kind != plan["trigger"]:
            raise Conflict()
        if kind == "event" and b["event"] != plan["event"]:
            raise Conflict()
        if kind == "schedule":
            if now < pins["due"]:
                raise Conflict()
            pins["due"] = now + plan["interval"]
        return execute(plan, b["value"])
