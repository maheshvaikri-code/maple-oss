"""Shared directory tests use a private PostgreSQL cluster, never a site DSN."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator

import pytest

from maple.durable.db import Database
from tools._studio_directory import Conflict, Directory
from tools._studio_scim import Scim
from tools._studio_shared import SharedDirectory
from tools.durable_restore_drill import _command, _server

pytestmark = pytest.mark.skipif(
    os.name != "posix" or not hasattr(sqlite3.Connection, "serialize"),
    reason="Shared Studio needs POSIX and SQLite serialization",
)


@pytest.fixture(scope="module")
def cluster() -> Iterator[Database]:
    if os.geteuid() == 0 or not shutil.which("initdb"):
        pytest.skip("Use an unprivileged account with PostgreSQL tools")
    pytest.importorskip("pg8000")
    with TemporaryDirectory(prefix="shared-") as tmp:
        data = Path(tmp) / "db"
        _command(
            "initdb",
            "-D",
            str(data),
            "-U",
            "owner",
            "--auth-local=trust",
            "--auth-host=reject",
            "-E",
            "UTF8",
            "-c",
            "listen_addresses=",
            "-c",
            "unix_socket_directories=.",
            "-c",
            "port=5432",
        )
        with _server(data) as owner:
            yield owner


def config(path: Path, owner: Database) -> Path:
    data = dict(
        user=owner.user,
        database=owner.database,
        unix_sock=owner.unix_sock,
        key=secrets.token_hex(32),
    )
    path.parent.chmod(0o700)
    path.write_text(json.dumps(data))
    path.chmod(0o600)
    return path


def seed(path: Path, tenant: str) -> tuple[SharedDirectory, str, str]:
    directory = SharedDirectory(path, tenant, create=True)
    actor = "admin:alice"
    org = directory.change(
        actor, 0, dict(op="organization", name="Warehousing", workspace="parts")
    )
    user = directory.change(
        actor, 1, dict(op="user", org=org, username="sid", active=True)
    )
    role = directory.change(
        actor, 2, dict(op="role", org=org, name="Writer", access="author")
    )
    ticket = directory.change(
        actor, 3, dict(op="assign", id=user, operator="pg_login", role=role)
    )
    directory.change("admin:bob", 3, dict(op="approve", id=ticket))
    return directory, user, role


def test_private_config(tmp_path: Path) -> None:
    path = config(tmp_path / "config", Database("owner", "postgres", unix_sock="/no"))
    path.chmod(0o644)
    with pytest.raises(ValueError, match="private"):
        SharedDirectory(path, "unsafe")
    path.chmod(0o600)
    symlink = tmp_path / "link"
    symlink.symlink_to(path)
    with pytest.raises(ValueError):
        SharedDirectory(symlink, "unsafe")
    data = json.loads(path.read_text())
    for invalid in (dict(key="a"), dict(port=True), dict(password="bad")):
        path.write_text(json.dumps({**data, **invalid}))
        with pytest.raises(ValueError, match="configuration"):
            SharedDirectory(path, "unsafe")


def test_shared_processes_and_contention(tmp_path: Path, cluster: Database) -> None:
    path = config(tmp_path / "config", cluster)
    directory, user, _ = seed(path, "concurrency")
    other = SharedDirectory(path, "concurrency")
    session = directory.open_session(user, "parts", "pg_login", "author")
    assert other.check(session) == "author"
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from tools._studio_shared import SharedDirectory as D; "
            "import sys,pathlib; d=D(pathlib.Path(sys.argv[1]),'concurrency'); "
            "d.change('admin:zoe',4,dict(op='revoke',id=sys.argv[2]))",
            str(path),
            session,
        ],
        check=True,
        timeout=15,
    )
    with pytest.raises(ValueError):
        directory.check(session)
    org = other.snapshot()["organizations"][0]["id"]

    def rename(name: str) -> bool:
        try:
            other.change("admin:bob", 4, dict(op="rename", id=org, name=name))
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(rename, ["A", "B"])) == 1
    assert directory.snapshot()["version"] == 5
    with pytest.raises(Conflict):
        directory.change(
            "admin:bob", 5, dict(op="user", org=org, username="SID", active=True)
        )
    assert other.snapshot()["version"] == 5
    path.chmod(0o644)
    with pytest.raises(ValueError):
        other.snapshot()


def test_integrity_and_freshness(tmp_path: Path, cluster: Database) -> None:
    path = config(tmp_path / "config", cluster)
    directory = SharedDirectory(path, "integrity", create=True)
    with pytest.raises(ValueError):
        SharedDirectory(path, "absent")
    with pytest.raises(ValueError):
        SharedDirectory(config(tmp_path / "other", cluster), "integrity")
    with cluster._transaction() as cur:
        cur.execute(
            "SELECT image,tag FROM public.maple_studio_directory_v1 "
            "WHERE tenant='integrity'"
        )
        prior = cur.fetchone()
    directory.change("admin:alice", 0, dict(op="organization", name="A", workspace="a"))
    witness = directory.checkpoint()
    with cluster._transaction() as cur:
        cur.execute(
            "UPDATE public.maple_studio_directory_v1 SET image=%s "
            "WHERE tenant='integrity'",
            (prior[0],),
        )
    with pytest.raises(ValueError, match="unauthenticated"):
        directory.snapshot()
    with cluster._transaction() as cur:
        cur.execute(
            "UPDATE public.maple_studio_directory_v1 SET tag=%s "
            "WHERE tenant='integrity'",
            (prior[1],),
        )
    with pytest.raises(ValueError, match="mismatch"):
        directory.verify_checkpoint(witness)


def test_witnessed_recovery(tmp_path: Path, cluster: Database) -> None:
    path = config(tmp_path / "config", cluster)
    directory, user, role = seed(path, "recovery")
    backup = tmp_path / "backup"
    stale = directory.export_backup(backup)
    with pytest.raises(ValueError):
        directory.export_backup(backup)
    with pytest.raises(ValueError):
        Directory(backup, "recovery")
    session = directory.open_session(user, "parts", "pg_login", "author")
    with pytest.raises(Conflict):
        directory.restore_backup(backup, stale)
    directory.change("admin:alice", 4, dict(op="access", id=role, access="read"))
    latest = tmp_path / "latest"
    witness = directory.export_backup(latest)
    directory.verify_checkpoint(witness)
    with pytest.raises(ValueError):
        directory.restore_backup(latest, stale)
    with pytest.raises(ValueError):
        SharedDirectory.recover(path, "recovery", latest, witness)
    with pytest.raises(ValueError):
        SharedDirectory.recover(path, "wrong-tenant", latest, witness)
    assert directory.check(session) == "author"
    directory.restore_backup(latest, witness)
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE fresh")
    target = tmp_path / "target"
    target.write_text(json.dumps(dict(json.loads(path.read_text()), database="fresh")))
    target.chmod(0o600)
    with pytest.raises(ValueError):
        SharedDirectory.recover(target, "recovery", backup, witness)
    recovered = SharedDirectory.recover(target, "recovery", latest, witness)
    for active in (directory, recovered):
        state = active.snapshot()
        assert state["version"] == 5
        assert state["users"][0]["role"] == state["users"][0]["operator"] == ""
        assert state["approvals"] == state["sessions"] == []
        assert state["audit"][0]["action"] == "restore"
        with pytest.raises(ValueError):
            active.check(session)
        with pytest.raises(ValueError):
            active.open_session(user, "parts", "pg_login", "author")


def test_retention_removes_alias_from_next_backup(
    tmp_path: Path, cluster: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = config(tmp_path / "config", cluster)
    directory = SharedDirectory(path, "retention", create=True)
    org = directory.change(
        "admin:bob", 0, dict(op="organization", name="A", workspace="a")
    )
    label = "synthetic-retirement-label"
    member = directory.change(
        "scim", 1, dict(op="user", org=org, username=label, active=True)
    )
    directory.change("scim", 2, dict(op="retire", id=member))
    backup = tmp_path / "before"
    directory.export_backup(backup)
    assert label.encode() in backup.read_bytes()
    monkeypatch.setattr("tools._studio_directory.time.time", lambda: 4102444800)
    assert directory.prune(1) == (1, 0, 0)
    cleaned = tmp_path / "after"
    directory.export_backup(cleaned)
    assert label.encode() not in cleaned.read_bytes()


def test_database_outage_denies_live_session(tmp_path: Path, cluster: Database) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE outage")
    path = config(
        tmp_path / "config", Database("owner", "outage", unix_sock=cluster.unix_sock)
    )
    directory, user, _ = seed(path, "offline")
    session = directory.open_session(user, "parts", "pg_login", "author")
    assert directory.check(session) == "author"
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("ALTER DATABASE outage ALLOW_CONNECTIONS false")
    with pytest.raises(ValueError, match="unavailable"):
        directory.check(session, touch=True)
    for resource in ("Users", "ServiceProviderConfig"):
        status, body = Scim(directory, "unavailable").handle(
            "GET", "/scim/v2/" + resource, {}
        )
        assert status == 503 and body["status"] == "503"
        assert "scimType" not in body
