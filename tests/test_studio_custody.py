"""Verify native administrator controls on a private PostgreSQL instance."""

from __future__ import annotations

import json
import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from maple.durable.db import Database
from tests.test_studio_shared import cluster as cluster
from tests.test_studio_shared import config
from tools._studio_auth import create_local
from tools._studio_custody import Custody
from tools._studio_directory import Conflict

pytestmark = pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Native Studio requires POSIX and Python 3.11+",
)


def _settings(username: str) -> dict[str, str]:
    return create_local(username, secrets.token_hex(16), secrets.token_bytes(20))


def _admin(store: Custody, name: str, minutes: int = 0) -> Custody:
    settings = _settings(name)
    actor = "admin:" + name.lower()
    store.register(actor, settings, minutes=minutes)
    admin = Custody(store.path, store.tenant)
    admin.bind_admin(actor, settings)
    return admin


def test_binding_and_revocation(tmp_path: Path, cluster: Database) -> None:
    path = config(tmp_path / "config", cluster)
    store = Custody(path, "lab", create=True)
    setup = _settings("Alice")
    actor = "admin:alice"
    invalid: tuple[Any, ...] = (-1, 31, True, 0.5)
    for minutes in invalid:
        with pytest.raises(ValueError):
            store.register(actor, setup, minutes=minutes)
    with pytest.raises(ValueError):
        store.register("admin:bob", setup)
    with pytest.raises(ValueError):
        store.register(actor, dict(setup, secret="invalid"))
    with pytest.raises(ValueError):
        store.bind_admin(actor, setup)
    store.register(actor, setup)
    with pytest.raises(Conflict):
        store.register("admin:bob", dict(setup, username="Bob"))
    with pytest.raises(Conflict):
        store.register("admin:bob", dict(_settings("bob"), secret=setup["secret"]))
    with pytest.raises(ValueError):
        store.event(actor, "login", "admin")
    with pytest.raises(ValueError):
        store.change(actor, 0, dict(op="organization", name="Lab", workspace="lab"))
    with pytest.raises(ValueError):
        store.require_admin()
    a = Custody(path, "lab")
    with pytest.raises(ValueError):
        a.bind_admin(actor, dict(setup, digest=secrets.token_hex(32)))
    a.bind_admin(actor, setup)
    a.require_admin()
    assert not a.emergency and a.emergency_until == 0
    with pytest.raises(ValueError):
        a.bind_admin(actor, setup)
    a.event(actor, "login", "admin")
    with pytest.raises(ValueError):
        a.event("admin:bob", "denied", "admin")
    org = a.change(actor, 0, dict(op="organization", name="A", workspace="a"))
    u = store.change("scim", 1, dict(op="user", org=org, username="bob", active=True))
    role = a.change(actor, 2, dict(op="role", org=org, name="R", access="author"))
    ticket = a.change(actor, 3, dict(op="assign", id=u, role=role, operator="author"))
    b = _admin(store, "bob")
    with pytest.raises(ValueError):
        a.change("admin:bob", 3, dict(op="approve", id=ticket))
    assert len(b.snapshot()["approvals"]) == 1
    store.revoke_admin(actor)
    assert b.snapshot()["approvals"] == []
    with pytest.raises(Conflict):
        b.change("admin:bob", 4, dict(op="approve", id=ticket))
    with pytest.raises(ValueError):
        a.snapshot()
    with pytest.raises(ValueError):
        a.require_admin()
    with pytest.raises(ValueError):
        a.change(actor, 4, dict(op="active", id=u, active=False))
    with pytest.raises(ValueError):
        a.event(actor, "login", "admin")
    with pytest.raises(ValueError):
        Custody(path, "lab").bind_admin(actor, setup)
    with pytest.raises(Conflict):
        store.register(actor, _settings("alice"))
    history = b.snapshot()["audit"]
    assert history[0]["action"] == "revoke_admin" and history[0]["target"] == actor
    assert all(
        v not in json.dumps(history) for k, v in setup.items() if k != "username"
    )


def test_containment_only(tmp_path: Path, cluster: Database) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE containment")
    path = config(tmp_path / "config", replace(cluster, database="containment"))
    store = Custody(path, "lab", create=True)
    a, b = _admin(store, "a"), _admin(store, "b")
    e = _admin(store, "pager", minutes=30)
    actor = "admin:pager"
    assert e.emergency and e.emergency_until > 0
    org = a.change("admin:a", 0, dict(op="organization", name="A", workspace="a"))
    user = store.change(
        "scim", 1, dict(op="user", org=org, username="worker", active=True)
    )
    role = a.change("admin:a", 2, dict(op="role", org=org, name="R", access="author"))
    grant = dict(op="assign", id=user, role=role, operator="worker")
    ticket = a.change("admin:a", 3, grant)
    denied: list[dict] = [
        grant,
        dict(op="active", id=user, active=True),
        dict(op="approve", id=ticket),
        dict(op="reject", id=ticket),
        dict(op="team", org=org, name="T", members=[user]),
        dict(op="members", id=user, members=[]),
        dict(op="access", id=role, access="reviewer"),
        dict(op="retire", id=user),
    ]
    for cmd in denied:
        with pytest.raises(ValueError, match="containment"):
            e.change(actor, 3, cmd)
    with pytest.raises(ValueError):
        e.change("scim", 3, dict(op="active", id=user, active=True))
    with pytest.raises(ValueError):
        e.revoke_admin("admin:a")
    with pytest.raises(ValueError):
        e.register("admin:other", _settings("other"))
    with pytest.raises(ValueError):
        e.prune(1)
    assert len(e.snapshot()["approvals"]) == 1
    b.change("admin:b", 3, dict(op="approve", id=ticket))
    with pytest.raises(ValueError):
        e.open_session(user, "a", "worker", "author")
    sid = store.open_session(user, "a", "worker", "author")
    e.change(actor, 4, dict(op="revoke", id=sid))
    with pytest.raises(ValueError):
        store.check(sid)
    e.change(actor, 4, dict(op="active", id=user, active=False))
    e.change(actor, 5, dict(op="assign", id=user, role="", operator=""))
    row = e.snapshot()["users"][0]
    assert not row["active"] and not row["role"]
    with store._cursor(write=True) as cur:
        cur.execute("UPDATE administrators SET expires=1 WHERE actor=%s", (actor,))
    with pytest.raises(ValueError):
        e.snapshot()
    with pytest.raises(ValueError):
        e.change(actor, 6, dict(op="active", id=user, active=False))


def test_single_concurrent_binding(tmp_path: Path, cluster: Database) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE attempts")
    path = config(tmp_path / "config", replace(cluster, database="attempts"))
    store = Custody(path, "lab", create=True)
    profile = _settings("a")
    store.register("admin:a", profile, minutes=1)

    def try_bind(_: int) -> bool:
        try:
            store.bind_admin("admin:a", profile)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(try_bind, range(2))) == 1
