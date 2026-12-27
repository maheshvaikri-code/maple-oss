"""Native Studio archive and key custody on a disposable PostgreSQL cluster."""

from __future__ import annotations

import json
import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from maple.durable.db import Database
from tests.test_studio_shared import cluster as cluster
from tests.test_studio_shared import config
from tools._studio_auth import create_local
from tools._studio_custody import Custody
from tools._studio_evidence import archive, rotate, verify_archive, verify_history
from tools._studio_native import NativeDirectory

pytestmark = pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="PostgreSQL directory requires POSIX and Python 3.11+",
)


def test_history(
    tmp_path: Path, cluster: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = config(tmp_path / "private", cluster)
    d = NativeDirectory(cfg, "lab", create=True)
    with d._cursor(write=True) as cur:
        cur.execute("""INSERT INTO audit(at,actor,action,target)
               SELECT 1,'operator','login',i::text FROM generate_series(1,1025) i""")
    path = tmp_path / "archive"
    witness = archive(d, path)
    verify_history(d, witness)
    assert len(witness) == 64 and path.stat().st_mode & 0o777 == 0o600
    records = path.read_bytes()
    assert json.loads(cfg.read_text())["key"].encode() not in records
    events = [json.loads(line) for line in records.splitlines()[1:]]
    assert [event["target"] for event in events[-1025:]] == [
        str(i) for i in range(1, 1026)
    ]
    with pytest.raises(ValueError):
        archive(d, path)
    assert path.read_bytes() == records
    with d._cursor(write=True) as cur:
        # Restored identity columns can contain explicitly supplied sequence numbers.
        cur.execute(
            "INSERT INTO audit(at,actor,action,target,rowid) OVERRIDING SYSTEM VALUE "
            "VALUES (2,'operator','logout','1',0)"
        )
    with pytest.raises(ValueError):
        verify_history(d, witness)
    other = config(tmp_path / "other", cluster)

    def offline(self: Database) -> None:
        pytest.fail("Archive verification attempted a database connection")

    monkeypatch.setattr(Database, "connect", offline)
    verify_archive(cfg, "lab", path, witness)
    for secret, tenant, token in [
        (other, "lab", witness),
        (cfg, "other", witness),
        (cfg, "lab", ""),
        (cfg, "lab", witness + "0"),
    ]:
        with pytest.raises(ValueError):
            verify_archive(secret, tenant, path, token)
    for corrupt in [
        records + b"\n",
        records[:-1],
        records.replace(b"login", b"other", 1),
    ]:
        path.write_bytes(corrupt)
        with pytest.raises(ValueError):
            verify_archive(cfg, "lab", path, witness)
    path.write_bytes(records)
    path.chmod(0o644)
    with pytest.raises(ValueError):
        verify_archive(cfg, "lab", path, witness)


def test_rotation(tmp_path: Path, cluster: Database) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE rotation")
    db = replace(cluster, database="rotation")
    old = config(tmp_path / "old", db)
    wrong = config(tmp_path / "wrong", cluster)
    d = NativeDirectory(old, "lab", create=True)
    path = tmp_path / "archive"
    witness = archive(d, path)
    for refused in [old, wrong]:
        with pytest.raises(ValueError):
            rotate(d, refused)
    verify_history(d, witness)

    def attempt(path: Path) -> bool:
        try:
            rotate(d, path)
            return True
        except ValueError:
            return False

    candidates = [config(tmp_path / name, db) for name in ("a", "b")]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, candidates))
    assert sum(results) == 1
    current = candidates[results.index(True)]
    with pytest.raises(ValueError):
        d.snapshot()
    for stale in (old, candidates[results.index(False)]):
        with pytest.raises(ValueError):
            NativeDirectory(stale, "lab")
    active = NativeDirectory(current, "lab")
    assert active.snapshot()["audit"][0]["action"] == "rotate"
    with pytest.raises(ValueError):
        rotate(active, old)
    verify_archive(old, "lab", path, witness)
    with pytest.raises(ValueError):
        verify_archive(current, "lab", path, witness)
    latest = tmp_path / "latest"
    token = archive(active, latest)
    verify_history(active, token)
    verify_archive(current, "lab", latest, token)


def test_rotation_and_archive_require_custody(
    tmp_path: Path, cluster: Database
) -> None:
    with cluster._connection() as conn:
        conn.autocommit = True
        conn.cursor().execute("CREATE DATABASE custody")
    db = replace(cluster, database="custody")
    old = config(tmp_path / "old", db)
    new = config(tmp_path / "new", db)
    store = Custody(old, "lab", create=True)
    profile = create_local("alice", secrets.token_urlsafe(20), secrets.token_bytes(20))
    store.register("admin:alice", profile, minutes=10)
    witness = archive(store, tmp_path / "archive")
    with store._cursor(write=True) as cur:
        cur.execute(
            "ALTER TABLE audit ADD CONSTRAINT simulate_error CHECK (action<>'rotate')"
        )
    with pytest.raises(ValueError):
        rotate(store, new)
    verify_history(store, witness)
    with pytest.raises(ValueError):
        NativeDirectory(new, "lab")
    store.bind_admin("admin:alice", profile)
    with pytest.raises(ValueError, match="maintenance"):
        rotate(store, new)
    with pytest.raises(ValueError, match="maintenance"):
        archive(store, tmp_path / "denied")
    with pytest.raises(ValueError, match="maintenance"):
        verify_history(store, witness)
    assert not (tmp_path / "denied").exists()
