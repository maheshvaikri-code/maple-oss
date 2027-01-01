"""Dedicated loopback boundary for the synthetic Web Fleet lab."""

from __future__ import annotations

import re
from collections.abc import Callable
from http.server import ThreadingHTTPServer
from typing import Any
from uuid import UUID

from fleet_access import Access
from fleet_runs import Runs
from fleet_skills import events, observe, registry
from gateway import Dispatch, _serve

from maple.durable import Database

__all__ = ["server"]

_ASSETS = {
    "/": ("../../tools/studio/fleet.html", "text/html"),
    "/fleet.css": ("../../tools/studio/fleet.css", "text/css"),
    "/fleet.js": ("../../tools/studio/fleet.js", "text/javascript"),
    "/fleet-sdk.js": ("dist/fleet.js", "text/javascript"),
}
_FIELDS = {
    "snapshot": set(),
    "events": set(),
    "get": {"id"},
    "submit": {"workflow", "context", "key"},
    "decide": {"id", "digest", "approved", "key"},
    "branch": {"id", "digest", "index", "changes", "key"},
    "revoke": {"actor"},
    "logout": set(),
    "dispatch": {"worker", "paused", "revision"},
}
_READ = {"snapshot", "events", "get", "logout"}
_LIMIT = 100
_Record = dict[str, Any]


def _validate(action: str, body: _Record) -> None:
    if action not in _FIELDS or body.keys() != _FIELDS[action]:
        raise ValueError
    if "key" in body:
        key = body["key"]
        if type(key) is not str or len(key) != 36:
            raise ValueError
        uid = UUID(key)
        if uid.version != 4 or str(uid) != key:
            raise ValueError
    if "digest" in body and (
        type(body["digest"]) is not str
        or not re.fullmatch("[a-f0-9]{64}", body["digest"])
    ):
        raise ValueError
    if action == "revoke" and (
        type(body["actor"]) is not str
        or not re.fullmatch("[A-Za-z0-9_.@-]{1,100}", body["actor"])
    ):
        raise ValueError


def _check_budget(skills: dict[str, _Record], name: str, context: _Record) -> None:
    if type(name) is not str or name not in skills or type(context) is not dict:
        raise ValueError
    skill = skills[name]
    skill["validate"](context)
    if skill["cost"](context) > skill["budget"]:
        raise PermissionError


def server(
    db: Database,
    verify: Callable[[str], tuple[str, str]],
    grants: dict[tuple[str, str], tuple[str, str, str]],
    *,
    port: int = 0,
) -> ThreadingHTTPServer:
    """Bind an installed lab database to a host verifier and trusted grant map."""
    access = Access(db)
    bindings = grants.copy()

    def exchange(action: str, body: _Record) -> _Record:
        if (
            action != "exchange"
            or body.keys() != {"assertion"}
            or type(body["assertion"]) is not str
        ):
            raise ValueError
        return {"token": access.exchange(body["assertion"], verify, bindings)}

    def bind(token: str) -> Dispatch:
        # _serve resolves the dispatch twice. Authorize and charge once, only
        # after framing and body checks, immediately before the operation.
        def dispatch(action: str, body: _Record) -> _Record:
            tenant, actor, role = access.authenticate(
                token, "read" if action in _READ else action
            )
            _validate(action, body)
            if action == "logout":
                access.revoke(token)
                return {"ok": True}
            if action == "revoke":
                if not any(
                    t == tenant and a == body["actor"] for t, a, _ in bindings.values()
                ):
                    raise ValueError
                access.revoke_actor(tenant, body["actor"], operator=actor)
                return {"ok": True}

            skills = registry(tenant, actor)
            runs = Runs(db, skills)
            if action == "dispatch":
                runs.dispatch(
                    tenant, actor, body["worker"], body["paused"], body["revision"]
                )
                return {"ok": True}
            if action == "get":
                return runs.get(tenant, body["id"])
            if action == "submit":
                _check_budget(skills, body["workflow"], body["context"])
                return runs.submit(
                    tenant, actor, body["workflow"], body["context"], body["key"]
                )
            if action == "decide":
                return runs.decide(
                    tenant,
                    actor,
                    body["id"],
                    body["digest"],
                    body["approved"],
                    body["key"],
                )
            if action == "branch":
                changes = body["changes"]
                if changes:
                    parent = runs.get(tenant, body["id"])
                    _check_budget(skills, parent["workflow"], changes)
                return runs.branch(
                    tenant,
                    actor,
                    body["id"],
                    body["digest"],
                    body["index"],
                    changes,
                    body["key"],
                )

            recent = runs.history(tenant)[:_LIMIT]
            if action == "events":
                return {"events": events(tenant, recent)}
            return dict(
                tenant=tenant,
                actor=actor,
                role=role,
                runs=recent,
                workers=runs.workers(tenant),
                skills=[
                    dict(name=name, revision=skill["revision"], budget=skill["budget"])
                    for name, skill in skills.items()
                ],
                context=runs.context(tenant, actor),
                metrics=observe(tenant, recent),
                audit=access.audit(tenant)[:_LIMIT] if role == "operator" else [],
            )

        return dispatch

    routes = ("/api/exchange", *(f"/api/{name}" for name in _FIELDS))
    return _serve(port, bind, _ASSETS, routes, fleet_exchange=exchange)
