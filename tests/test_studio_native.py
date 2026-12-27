"""Directory policy over real relational PostgreSQL in an isolated test cluster."""

from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from maple.durable.db import Database
from tests.test_studio_shared import cluster as cluster
from tests.test_studio_shared import config
from tools._studio_directory import Conflict, DirectoryUnavailable
from tools._studio_native import NativeDirectory
from tools._studio_scim import Scim

pytestmark = pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Native directory requires POSIX and the Python 3.11+ durable driver",
)

ALICE = "admin:alice"
BOB = "admin:bob"


def test_scope_and_membership(tmp_path: Path, cluster: Database) -> None:
    path = config(tmp_path / "cfg", cluster)
    directory = NativeDirectory(path, "lab", create=True)
    with pytest.raises(DirectoryUnavailable):
        NativeDirectory(path, "other")
    with pytest.raises(DirectoryUnavailable):
        NativeDirectory(config(tmp_path / "wrong", cluster), "lab")
    with pytest.raises(DirectoryUnavailable):
        NativeDirectory(path, "lab", create=True)
    org = directory.change(
        ALICE, 0, dict(op="organization", name="Straße", workspace="orders")
    )
    with pytest.raises(Conflict):
        directory.change(
            ALICE, 1, dict(op="organization", name="STRASSE", workspace="supply")
        )
    second = directory.change(
        ALICE, 1, dict(op="organization", name="Supply", workspace="supply")
    )
    sam = directory.change(
        "scim", 2, dict(op="user", org=org, username="Sam", active=True)
    )
    with pytest.raises(Conflict):
        directory.change(
            "scim", 3, dict(op="user", org=org, username="SAM", active=True)
        )
    pat = directory.change(
        "scim", 3, dict(op="user", org=org, username="Pat", active=True)
    )
    foreign = directory.change(
        "scim", 4, dict(op="user", org=second, username="Sam", active=True)
    )
    team = directory.change(
        "scim", 5, dict(op="team", org=org, name="North", members=[])
    )
    directory.change("scim", 6, dict(op="members", id=team, members=[pat, sam]))
    with pytest.raises(ValueError):
        directory.change("scim", 7, dict(op="members", id=team, members=[sam, foreign]))
    assert directory.snapshot()["teams"][0]["members"] == [pat, sam]
    role = directory.change(
        ALICE, 7, dict(op="role", org=second, name="External", access="author")
    )
    with pytest.raises(ValueError):
        directory.change(
            ALICE, 8, dict(op="assign", id=sam, operator="login", role=role)
        )
    assert not directory.snapshot()["approvals"]
    client = Scim(directory, org)
    status, page = client.handle("GET", "/scim/v2/Users?startIndex=2&count=1", {})
    assert (
        status == 200
        and page["totalResults"] == 2
        and page["Resources"][0]["id"] == pat
    )

    def attempt(name: str) -> bool:
        try:
            directory.change(ALICE, 8, dict(op="rename", id=org, name=name))
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(attempt, ["US", "UK"])) == 1
    assert NativeDirectory(path, "lab").snapshot()["version"] == 9
    path.chmod(0o644)
    with pytest.raises(DirectoryUnavailable):
        directory.snapshot()


def test_access_and_retention(
    tmp_path: Path, cluster: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE retention")
    path = config(tmp_path / "config", replace(cluster, database="retention"))
    directory = NativeDirectory(path, "lab", create=True)
    other = NativeDirectory(path, "lab")
    org = directory.change(
        ALICE, 0, dict(op="organization", name="A", workspace="orders")
    )
    role = directory.change(
        ALICE, 1, dict(op="role", name="Writers", org=org, access="author")
    )
    user = directory.change(
        "scim", 2, dict(op="user", org=org, username="Sam", active=True)
    )
    team = directory.change(
        ALICE, 3, dict(op="team", name="South", org=org, members=[user])
    )
    ticket = directory.change(
        ALICE, 4, dict(op="assign", id=user, operator="ops  login", role=role)
    )
    assert other.snapshot()["approvals"][0]["id"] == ticket

    def start() -> str:
        return directory.open_session(user, "orders", "ops  login", "author")

    with pytest.raises(ValueError):
        start()
    with pytest.raises(ValueError):
        directory.change(ALICE, 4, dict(op="approve", id=ticket))
    other.change(BOB, 4, dict(op="approve", id=ticket))
    session = start()
    assert other.snapshot()["sessions"][0]["user"] == user
    assert other.check(session, touch=True) == "author"
    other.change(BOB, 5, dict(op="revoke", id=session))
    with pytest.raises(ValueError):
        directory.check(session)
    ticket = other.change(BOB, 5, dict(op="access", id=role, access="read"))
    directory.change(ALICE, 5, dict(op="approve", id=ticket))
    session = start()
    assert directory.check(session) == "read"
    other.close_session(session)
    directory.event("operator", "denied", user)
    session = start()
    directory.change("scim", 6, dict(op="active", id=user, active=False))
    directory.change("scim", 7, dict(op="active", id=user, active=True))
    with pytest.raises(ValueError):
        other.check(session)
    directory.change("scim", 8, dict(op="retire", id=user))
    directory.change("scim", 9, dict(op="retire", id=team))
    assert directory.prune(1) == (0, 0, 0)
    monkeypatch.setattr("tools._studio_directory.time.time", lambda: 4102444800)
    assert directory.prune(1) == (1, 1, 3)
    snapshot = other.snapshot()
    assert not snapshot["users"] and not snapshot["teams"]
    assert snapshot["audit"][0]["action"] == "prune"
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("ALTER DATABASE retention ALLOW_CONNECTIONS false")
    with pytest.raises(DirectoryUnavailable):
        directory.snapshot()


def test_native_audit_beyond_serialized_limit(
    tmp_path: Path, cluster: Database
) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE history")
    path = config(tmp_path / "private", replace(cluster, database="history"))
    directory = NativeDirectory(path, "lab", create=True)
    with directory._cursor(write=True) as cur:
        cur.execute(
            """INSERT INTO audit(at,actor,action,target)
            SELECT 1,'operator','login',lpad(i::text,32,'0') FROM generate_series(1,200000) i"""
        )
        cur.execute("SELECT pg_relation_size('audit')")
        assert cur.fetchone()[0] > 16 * 1024 * 1024
    directory.change(ALICE, 0, dict(op="organization", name="A", workspace="orders"))
    view = NativeDirectory(path, "lab").snapshot()
    assert view["version"] == 1 and len(view["audit"]) == 200
    assert view["audit"][0]["action"] == "organization"
    org = view["organizations"][0]["id"]
    user = directory.change(
        "scim", 1, dict(op="user", org=org, username="writer", active=True)
    )
    role = directory.change(
        ALICE, 2, dict(op="role", org=org, name="Writer", access="author")
    )
    request = directory.change(
        ALICE, 3, dict(op="assign", id=user, operator="writer", role=role)
    )
    peer = NativeDirectory(path, "lab")
    peer.change(BOB, 3, dict(op="approve", id=request))
    session = directory.open_session(user, "orders", "writer", "author")
    assert peer.check(session, touch=True) == "author"
    directory.change(ALICE, 4, dict(op="revoke", id=session))
    with pytest.raises(ValueError, match="Session unavailable"):
        peer.check(session, touch=True)
