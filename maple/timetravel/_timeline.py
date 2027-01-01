# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Trusted host interface to immutable workflow execution segments (ADR 266)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from maple.autonomy.workflow import Workflow, _copy_json, _valid_identifier
from maple.durable import Database

from ._engine import execute
from ._history import parse, sanitize
from ._store_v2 import Store

_Record = dict[str, Any]
_Factory = Callable[[str], Workflow]
_Reducers = dict[str, Callable[[Any, Any], Any]]


@dataclass(frozen=True)
class _Definition:
    revision: str
    factory: _Factory
    models: tuple[str, ...]
    editable: tuple[str, ...]
    reducers: _Reducers
    routes: tuple[str, ...]


def _names(values: tuple[str, ...]) -> None:
    if (
        type(values) is not tuple
        or any(_valid_identifier(v, "name") for v in values)
        or len(set(values)) != len(values)
    ):
        raise ValueError("expected unique identifiers")


def _detach(value: Any) -> Any:
    result = _copy_json(value, max_state_bytes=4 * 1024 * 1024)
    if result.is_err():
        raise ValueError("invalid timeline data")
    return result.unwrap()


def _frame(payload: _Record, index: int) -> _Record:
    if type(index) is not int or not 0 <= index < len(payload["frames"]):
        raise ValueError("invalid checkpoint index")
    frames: list[_Record] = payload["frames"]
    return frames[index]


def export_history(
    tenant: str, source: str, frames: list[_Record], fields: tuple[str, ...]
) -> bytes:
    """Project trusted native snapshots onto reviewed scalar fields."""
    return sanitize(tenant, source, frames, fields)


class WorkflowTimeline:
    """One host-assigned identity on a dedicated simulation database."""

    def __init__(self, db: Database, tenant: str, actor: str, *, role: str = "reader"):
        if role not in ("reader", "runner", "archivist"):
            raise ValueError("invalid timeline role")
        self._role = role
        self._store = Store(db, tenant, actor)
        self._registry: dict[str, _Definition] = {}

    def _require(self, role: str) -> None:
        if self._role != role:
            raise PermissionError("timeline role required")

    def install(self) -> None:
        self._require("archivist")
        self._store.install()

    def register(
        self,
        name: str,
        revision: str,
        factory: _Factory,
        *,
        models: tuple[str, ...] = ("offline",),
        editable: tuple[str, ...] = (),
        reducers: _Reducers | None = None,
        routes: tuple[str, ...] = (),
    ) -> None:
        """Pin local code and allowed controls for a single workflow revision."""
        self._require("runner")
        for values in ((name,), (revision,), models, editable, routes):
            _names(values)
        if name in self._registry or not models or not callable(factory):
            raise ValueError("invalid or duplicate registration")
        if reducers is not None and (
            not isinstance(reducers, dict)
            or any(k not in editable or not callable(v) for k, v in reducers.items())
        ):
            raise ValueError("reducers require editable fields")
        self._registry[name] = _Definition(
            revision, factory, models, editable, dict(reducers or {}), routes
        )

    def get(self, uid: str, *, archived: bool = False) -> _Record:
        if archived:
            self._require("archivist")
        return self._store.get(uid, archived=archived)

    def history(self, *, archived: bool = False) -> list[_Record]:
        if archived:
            self._require("archivist")
        return self._store.list(archived=archived)

    def lookup(self, key: str, *, archived: bool = False) -> _Record:
        if archived:
            self._require("archivist")
        return self._store.lookup(key, archived=archived)

    def replay(self, uid: str, index: int) -> _Record:
        """Inspect without invoking any workflow code."""
        return _frame(self.get(uid)["payload"], index)

    def compare(self, left: str, right: str) -> _Record:
        a, b = (self.get(uid)["payload"] for uid in (left, right))
        if (a["workflow"], a["revision"]) != (b["workflow"], b["revision"]):
            raise ValueError("different workflow or revision")
        x, y = a["frames"][-1], b["frames"][-1]
        old, new = x["state"], y["state"]
        changed = sorted(
            k
            for k in old.keys() | new.keys()
            if k not in old
            or k not in new
            or json.dumps(old[k], sort_keys=True) != json.dumps(new[k], sort_keys=True)
        )
        return {
            "changed": changed,
            "models": [a["model"], b["model"]],
            "statuses": [x["status"], y["status"]],
            "steps": [x["step_count"], y["step_count"]],
        }

    def run(
        self, name: str, state: _Record, *, key: str, model: str = "offline"
    ) -> _Record:
        self._require("runner")
        if type(state) is not dict:
            raise ValueError("expected initial state")
        return self._execute("run", name, key, model, initial=_detach(state))

    def rerun(
        self, uid: str, digest: str, index: int, *, key: str, model: str | None = None
    ) -> _Record:
        return self._branch("rerun", uid, digest, index, key, model)

    def fork(
        self,
        uid: str,
        digest: str,
        index: int,
        changes: _Record,
        *,
        key: str,
        model: str | None = None,
        as_node: str | None = None,
    ) -> _Record:
        if type(changes) is not dict:
            raise ValueError("expected edits")
        return self._branch(
            "fork", uid, digest, index, key, model, changes=changes, as_node=as_node
        )

    def resume(self, uid: str, digest: str, answer: Any, *, key: str) -> _Record:
        return self._branch("resume", uid, digest, None, key, None, answer=answer)

    def _branch(
        self,
        kind: str,
        uid: str,
        digest: str,
        index: int | None,
        key: str,
        model: str | None,
        **options: Any,
    ) -> _Record:
        self._require("runner")
        source = self.get(uid)["payload"]
        if source["kind"] == "import":
            raise PermissionError("inspection-only evidence")
        name = source["workflow"]
        if (
            name not in self._registry
            or source["revision"] != self._registry[name].revision
        ):
            raise RuntimeError("workflow revision unavailable")
        if kind == "resume":
            index = len(source["frames"]) - 1
        if index is None:
            raise ValueError("checkpoint required")
        cp = _frame(source, index)
        allowed = (
            ("interrupted",)
            if kind == "resume"
            else ("running", "interrupted", "completed")
        )
        if cp["status"] not in allowed:
            raise ValueError("unsupported checkpoint")
        selected = source["model"] if model is None else model
        return self._execute(
            kind, name, key, selected, uid, digest, index, cp, **_detach(options)
        )

    def _execute(
        self,
        kind: str,
        name: str,
        key: str,
        model: str,
        parent: str | None = None,
        digest: str | None = None,
        index: int | None = None,
        checkpoint: _Record | None = None,
        **options: Any,
    ) -> _Record:
        definition = self._registry[name]
        route = options.get("as_node")
        if (
            model not in definition.models
            or (route is not None and route not in definition.routes)
            or any(k not in definition.editable for k in options.get("changes", {}))
        ):
            raise ValueError("unregistered model, route or field")
        payload: _Record = dict(
            kind=kind,
            workflow=name,
            revision=definition.revision,
            model=model,
            originIndex=index,
        )
        uid, prior = self._store.reserve(key, {**payload, **options}, parent, digest)
        if prior is not None:
            return prior
        graph = definition.factory(model)
        if not isinstance(graph, Workflow) or graph.name != name:
            raise RuntimeError("unexpected registered workflow")
        payload["frames"] = execute(
            graph,
            uid,
            checkpoint=checkpoint,
            resume=kind == "resume",
            reducers=definition.reducers,
            **options,
        )
        return self._store.finish(uid, payload)

    def import_history(
        self, raw: bytes, fields: tuple[str, ...], *, key: str
    ) -> _Record:
        self._require("archivist")
        data = parse(self._store.tenant, raw, fields)
        uid, prior = self._store.reserve(
            key, {"kind": "import", "checksum": data["checksum"]}
        )
        if prior is not None:
            return prior
        return self._store.finish(
            uid, dict(data, kind="import", revision=None, model=None, originIndex=None)
        )

    def archive(self, uid: str) -> None:
        self._require("archivist")
        self._store.archive(uid)

    def restore(self, uid: str) -> None:
        self._require("archivist")
        self._store.restore(uid)

    def hold(self, uid: str, enabled: bool) -> None:
        self._require("archivist")
        self._store.hold(uid, enabled)

    def sweep(self, days: int) -> list[str]:
        self._require("archivist")
        return self._store.sweep(days)

    def audit(self) -> list[_Record]:
        self._require("archivist")
        return self._store.audit()
