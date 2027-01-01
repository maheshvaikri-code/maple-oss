"""Private local project directory. Database bindings never come from the browser."""

from __future__ import annotations

import re
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any, Callable, Iterator
from uuid import uuid4

from tools._studio_directory import Conflict
from tools._workspace_store import Store

_Row = dict[str, Any]
_Meter = Callable[[int | None, bool | None], _Row]
_STAGES = ("development", "staging", "production")
_FIELDS = {
    "select": "scope",
    "create": "org name",
    "clone": "project name",
    "archive": "project",
    "restore": "project",
    "member": "project reviewer",
    "secret": "scope name",
    "unsecret": "scope name",
    "template": "scope name text",
    "share": "scope name target",
    "unshare": "scope name target",
    "quota": "scope limit paused",
}


def _name(value: str) -> str:
    if type(value) is not str or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,39}", value):
        raise ValueError("Invalid name")
    return value


def _parse(role: str, body: _Row) -> str:
    op = body.get("op")
    if (
        type(op) is not str
        or op not in _FIELDS
        or type(body.get("revision")) is not int
    ):
        raise ValueError
    if role != "author" and op != "select":
        raise PermissionError
    fields = _FIELDS[op].split()
    if body.keys() != {"op", "revision", *fields}:
        raise ValueError
    for key in fields:
        value = body[key]
        if key in ("name", "org"):
            _name(value)
        elif key in ("paused", "reviewer"):
            if type(value) is not bool:
                raise ValueError
        elif key == "limit":
            if type(value) is not int or not 1 <= value <= 128:
                raise ValueError
        elif key == "text":
            if type(value) is not str or not (
                value.strip() and len(value.encode()) <= 512 and value.isprintable()
            ):
                raise ValueError
        elif type(value) is not str or not re.fullmatch("[0-9a-f]{32}", value):
            raise ValueError
    return op


def _audit(state: _Row, role: str, op: str, project: str, detail: str) -> None:
    state["revision"] += 1
    state["audit"].insert(
        0,
        dict(
            at=datetime.now(timezone.utc).isoformat(),
            role=role,
            op=op,
            project=project,
            detail=detail,
        ),
    )
    del state["audit"][128:]


def _new(state: _Row, org: str, name: str, clone: str = "") -> str:
    projects = state["projects"]
    _name(org)
    _name(name)
    if len(projects) >= 32:
        raise Conflict("Project limit reached")
    for project in projects.values():
        if project["org"].casefold() == org.casefold() and (
            project["org"] != org or project["name"].casefold() == name.casefold()
        ):
            raise Conflict("Name reserved")
    pid = uuid4().hex
    projects[pid] = dict(
        id=pid,
        org=org,
        name=name,
        archived=False,
        reviewer=state["lab"] and not projects,
        environments={},
    )
    for stage in _STAGES:
        scope = uuid4().hex
        projects[pid]["environments"][stage] = scope
        base = state["envs"][projects[clone]["environments"][stage]] if clone else {}
        state["envs"][scope] = dict(
            project=pid,
            stage=stage,
            limit=base.get("limit", 32),
            paused=False,
            secrets=[],
            templates=deepcopy(base.get("templates", {})),
        )
    return pid


def _reserve(state: _Row, scope: str, fingerprints: tuple[str, str]) -> None:
    if (
        type(scope) is not str
        or scope not in state["envs"]
        or type(fingerprints) is not tuple
        or len(fingerprints) != 2
        or any(
            type(k) is not str or not re.fullmatch("[0-9a-f]{64}", k)
            for k in fingerprints
        )
        or fingerprints[0] == fingerprints[1]
    ):
        raise ValueError("Expected two distinct bound database fingerprints")
    pins = state.get("pins", {})
    for sid, pair in pins.items():
        if sid == scope:
            if pair != list(fingerprints):
                raise Conflict("Project binding changed")
        elif set(pair).intersection(fingerprints):
            raise Conflict("Database already reserved")
    if scope not in pins:
        state.setdefault("pins", {})[scope] = list(fingerprints)
        env = state["envs"][scope]
        pid = env["project"]
        state["projects"][pid]["reviewer"] = False
        _audit(
            state,
            "operator",
            "pin",
            pid,
            f"{env['stage']} bound, reviewer access requires a fresh grant",
        )


class Projects:
    """One trusted operator, author and reviewer. The lock covers scoped work."""

    def __init__(self, root: Path, *, lab: bool, org: str, name: str):
        self.lock = RLock()
        self.lab = lab
        self._bound: set[str] = set()
        self._pinned: set[str] = set()
        self._meters: dict[str, _Meter] = {}
        root.mkdir(mode=0o700, exist_ok=True)
        self._store = Store(root)
        try:
            state = self._store.load()
            if not state:
                state = dict(
                    format="studio-projects",
                    lab=lab,
                    revision=0,
                    projects={},
                    envs={},
                    links=[],
                    audit=[],
                    last={},
                )
                _new(state, org, name)
                self._store.save(state)
            if state.get("format") != "studio-projects" or state.get("lab") is not lab:
                raise ValueError("Catalog mismatch")
            project = next(iter(state["projects"].values()))
            if (project["org"], project["name"]) != (org, name):
                raise ValueError("Initial project mismatch")
            self.default: str = project["environments"]["development"]
            self._state = state
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        with self.lock:
            self._store.close()

    def resolve(self, org: str, name: str, environment: str) -> str:
        with self.lock:
            self._store.check()
            if environment in _STAGES:
                for p in self._state["projects"].values():
                    if (p["org"], p["name"]) == (org, name):
                        return str(p["environments"][environment])
            raise ValueError("Unknown environment")

    def register(self, org: str, name: str, environment: str) -> str:
        """Trusted launcher only. Persist metadata, never connection details."""
        with self.lock:
            if environment not in _STAGES:
                raise ValueError
            try:
                scope = self.resolve(org, name, environment)
            except ValueError:
                state = deepcopy(self._state)
                pid = _new(state, org, name)
                _audit(state, "operator", "register", pid, environment)
                self._commit(state)
                scope = self.resolve(org, name, environment)
            self.bind(scope)
            return scope

    def bind(self, scope: str) -> None:
        with self.lock:
            self._store.check()
            if scope not in self._state["envs"]:
                raise ValueError
            self._bound.add(scope)

    def pin(self, scope: str, fingerprints: tuple[str, str]) -> None:
        """Reserve each local DB for a single scope, even when it is offline."""
        with self.lock:
            self._store.check()
            if self.lab or scope not in self._bound:
                raise ValueError
            state = deepcopy(self._state)
            _reserve(state, scope, fingerprints)
            if state != self._state:
                self._commit(state)
            self._pinned.add(scope)

    def configure(
        self, bindings: dict[tuple[str, str, str], tuple[str, str]]
    ) -> dict[tuple[str, str, str], str]:
        """Validate the entire operator manifest before changing any grants."""
        with self.lock:
            self._store.check()
            if self.lab or not bindings:
                raise ValueError
            state = deepcopy(self._state)
            projects = {
                (p["org"], p["name"]): pid for pid, p in state["projects"].items()
            }
            scopes = {}
            for key, pair in bindings.items():
                org, name, stage = key
                if stage not in _STAGES:
                    raise ValueError
                if (org, name) not in projects:
                    pid = _new(state, org, name)
                    projects[org, name] = pid
                    _audit(state, "operator", "register", pid, stage)
                scope = state["projects"][projects[org, name]]["environments"][stage]
                _reserve(state, scope, pair)
                scopes[key] = scope
            if state != self._state:
                self._commit(state)
            self._bound.update(scopes.values())
            self._pinned.update(scopes.values())
            return scopes

    def meter(self, scope: str, callback: _Meter) -> None:
        with self.lock:
            self._store.check()
            if not self.lab or scope not in self._state["envs"]:
                raise ValueError
            env = self._state["envs"][scope]
            callback(env["limit"], env["paused"])
            self._meters[scope] = callback

    def _allowed(self, role: str, scope: str) -> bool:
        env = self._state["envs"].get(scope)
        if not env or not (self.lab or scope in self._pinned):
            return False
        p = self._state["projects"][env["project"]]
        return not p["archived"] and (
            role == "author" or (role == "reviewer" and p["reviewer"])
        )

    @contextmanager
    def guard(self, role: str, scope: str) -> Iterator[tuple[str, str, str]]:
        with self.lock:
            self._store.check()
            if type(scope) is not str or not self._allowed(role, scope):
                raise PermissionError
            env = self._state["envs"][scope]
            p = self._state["projects"][env["project"]]
            yield p["org"], p["name"], env["stage"]

    def _commit(self, state: _Row) -> None:
        self._store.check()
        self._store.save(state)
        self._state = state

    def _sync_limits(self) -> None:
        """Fence outdated edits when Studio's other quota editor changed a limit."""
        updated: _Row | None = None
        for scope, meter in self._meters.items():
            live = meter(None, None)
            env = self._state["envs"][scope]
            if (env["limit"], env["paused"]) != (live["limit"], live["paused"]):
                if updated is None:
                    updated = deepcopy(self._state)
                updated["envs"][scope].update(
                    limit=live["limit"], paused=live["paused"]
                )
                _audit(
                    updated,
                    "author",
                    "quota",
                    env["project"],
                    f"{env['stage']} limit {live['limit']} paused {live['paused']}",
                )
        if updated is not None:
            self._commit(updated)

    def request(self, role: str, active: str, body: _Row) -> _Row:
        with self.lock:
            self._store.check()
            if role not in ("author", "reviewer"):
                raise PermissionError
            if type(body) is not dict or type(active) is not str:
                raise ValueError
            self._sync_limits()
            if body:
                body = body.copy()
                op = _parse(role, body)
                if body["revision"] != self._state["revision"]:
                    raise Conflict("Refresh projects")
                state = deepcopy(self._state)
                pid, detail = self._change(state, role, active, op, body)
                _audit(state, role, op, pid, detail)
                scope = body.get("scope", "")
                meter = self._meters.get(scope) if op == "quota" else None
                if meter:
                    meter(body["limit"], body["paused"])
                try:
                    self._commit(state)
                except BaseException:
                    if meter:
                        old = self._state["envs"][scope]
                        try:
                            meter(old["limit"], old["paused"])
                        except BaseException:
                            # Block further work until the operator reconciles.
                            self.close()
                            raise
                    raise
            return self._snapshot(role, active)

    def _change(
        self, state: _Row, role: str, active: str, op: str, b: _Row
    ) -> tuple[str, str]:
        if op == "create":
            return _new(state, b["org"], b["name"]), b["name"]
        scope = b.get("scope", "")
        env = state["envs"].get(scope, {})
        pid = b.get("project", env.get("project"))
        p = state["projects"].get(pid)
        if op == "select":
            if not self._allowed(role, scope):
                raise PermissionError
            state["last"][role] = scope
            return pid, env["stage"]
        if not p or p["archived"] != (op == "restore"):
            raise Conflict("Project unavailable")
        if op == "clone":
            return _new(state, p["org"], b["name"], pid), p["name"]
        if op in ("archive", "restore", "member"):
            if self.default in p["environments"].values() and (
                self.lab or op != "member"
            ):
                raise Conflict("Initial project required")
            if op == "member":
                p["reviewer"] = b["reviewer"]
                return pid, "reviewer granted" if b["reviewer"] else "reviewer revoked"
            if op == "archive" and active in p["environments"].values():
                raise Conflict("Switch projects first")
            p["archived"] = op == "archive"
            return pid, p["name"]
        if op == "quota":
            if not self.lab:
                raise PermissionError
            env.update(limit=b["limit"], paused=b["paused"])
            return pid, f"{env['stage']} limit {b['limit']} paused {b['paused']}"
        name = b["name"]
        if op in ("secret", "unsecret"):
            aliases = env["secrets"]
            if op == "secret" and name not in aliases and len(aliases) < 16:
                aliases.append(name)
            elif op == "unsecret" and name in aliases:
                aliases.remove(name)
            else:
                raise Conflict("Check alias or limit")
        elif op == "template":
            if name in env["templates"] or len(env["templates"]) >= 16:
                raise Conflict("Check template name or limit")
            env["templates"][name] = b["text"]
        else:
            target = state["envs"].get(b["target"])
            if not target or target["project"] == pid or name not in env["templates"]:
                raise ValueError
            dest = state["projects"][target["project"]]
            if dest["org"] != p["org"]:
                raise PermissionError
            link = dict(scope=scope, name=name, target=b["target"])
            if op == "share" and link not in state["links"] and not dest["archived"]:
                if len(state["links"]) >= 256:
                    raise Conflict("Share limit reached")
                state["links"].append(link)
            elif op == "unshare" and link in state["links"]:
                state["links"].remove(link)
            else:
                raise Conflict("Share unavailable")
            return pid, f"{env['stage']} {name} → {dest['name']} {target['stage']}"
        return pid, (
            env["stage"] if op in ("secret", "unsecret") else f"{env['stage']} {name}"
        )

    def _snapshot(self, role: str, active: str) -> _Row:
        state = self._state
        author = role == "author"
        projects = {}
        for pid, p in state["projects"].items():
            if not author and (not p["reviewer"] or p["archived"]):
                continue
            environments = {}
            for stage, scope in p["environments"].items():
                env = state["envs"][scope]
                resource_rows = [
                    dict(name=name, text=text, source="", targets=[])
                    for name, text in env["templates"].items()
                ]
                for link in state["links"]:
                    if author and link["scope"] == scope:
                        for row in resource_rows:
                            if row["name"] == link["name"]:
                                row["targets"].append(link["target"])
                    if link["target"] == scope:
                        src = state["envs"][link["scope"]]
                        if not state["projects"][src["project"]]["archived"]:
                            name = link["name"]
                            resource_rows.append(
                                dict(
                                    name=name,
                                    text=src["templates"][name],
                                    source=link["scope"],
                                    targets=[],
                                )
                            )
                usage = dict(limit=env["limit"], paused=env["paused"], used=0)
                if scope in self._meters:
                    usage = self._meters[scope](None, None)
                environments[stage] = dict(
                    id=scope,
                    available=self._allowed(role, scope),
                    secrets=env["secrets"] if author else [],
                    resources=resource_rows,
                    **usage,
                )
            projects[pid] = dict(p, environments=environments)
        last = state["last"].get(role, "")
        if not self._allowed(role, last):
            last = next((sid for sid in state["envs"] if self._allowed(role, sid)), "")
        audit = state["audit"] if author else []
        return deepcopy(
            dict(
                revision=state["revision"],
                role=role,
                lab=self.lab,
                active=active if self._allowed(role, active) else last,
                last=last,
                projects=list(projects.values()),
                audit=audit,
            )
        )
