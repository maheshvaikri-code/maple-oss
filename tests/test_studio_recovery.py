"""Local Studio journal recovery into a new private file only."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from tools._studio_control_store import Store
from tools._studio_recovery import backup, restore

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Private POSIX directory")
AUTHOR = "a" * 32
REVIEWER = "b" * 32


def record(store: Store, name: str, at: int) -> None:
    point = dict(
        at=at,
        healthy=True,
        queued=2,
        active=1,
        errors=None,
        tokens=None,
        cost_nusd=None,
    )
    store.record(name, point, {"runtime.queue": "warning"}, at)


@pytest.fixture
def store(tmp_path: Path) -> Store:
    tmp_path.chmod(0o700)
    db = Store(tmp_path / "live", "tenant", "work", ["east", "west"], scope="directory")
    record(db, "east", 1)
    return db


def test_lost_source_revokes_pauses_preserves_history(
    store: Store, tmp_path: Path
) -> None:
    record(store, "west", 2)
    for name in ("east", "west"):
        store.command(name, "author", AUTHOR, {"op": "request"}, 3)
    east, west = store.read(3)["clusters"]

    def approve(row: dict) -> dict:
        return dict(op="approve", id=row["pending"]["id"])

    store.command("east", "reviewer", REVIEWER, approve(east), 4)
    before = store.read(4)
    path = tmp_path / "snapshot"
    witness = backup(store, path)
    assert witness == hashlib.sha256(path.read_bytes()).hexdigest()
    assert store.read(4) == before
    store.path.rename(tmp_path / "offline")
    target = tmp_path / "restored"
    restored = restore(store, path, target, witness, 5)
    assert not store.path.exists()
    assert restored.path == target
    assert hashlib.sha256(path.read_bytes()).hexdigest() == witness
    for file in (target, path):
        assert file.stat().st_mode & 0o777 == 0o600
        assert file.stat().st_nlink == 1
    expected = [dict(row, pending=None, muted_until=0) for row in before["clusters"]]
    assert restored.read(5) == dict(before, at=5, clusters=expected)
    with pytest.raises(ValueError):
        restored.command("west", "reviewer", REVIEWER, approve(west), 6)


@pytest.mark.parametrize(
    "sql",
    [
        "CREATE TABLE extra(i)",
        "UPDATE points SET payload='{\"at\":1}'",
        "UPDATE points SET minute=10",
        "UPDATE points SET payload=replace(payload,'true','1')",
        "UPDATE events SET status='bad'",
        "UPDATE outbox SET id='bad'",
        "UPDATE incidents SET sent=10",
        "UPDATE clusters SET name='unknown' WHERE name='west'",
        "UPDATE state SET clock=100000000",
        "WITH RECURSIVE n(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM n WHERE i<200) INSERT INTO events SELECT 1,'east','runtime.queue','warning' FROM n",
    ],
)
def test_bad_contents_even_with_matching_digest(
    store: Store, tmp_path: Path, sql: str
) -> None:
    with closing(sqlite3.connect(store.path)) as db, db:
        db.execute(sql)
    target = tmp_path / "copy"
    digest = hashlib.sha256(store.path.read_bytes()).hexdigest()
    with pytest.raises(ValueError):
        restore(store, store.path, target, digest, 100000000)
    with pytest.raises(ValueError):
        backup(store, target)
    assert not target.exists()


def test_witness_corruption_scope_and_clock(store: Store, tmp_path: Path) -> None:
    path, target = tmp_path / "copy", tmp_path / "new"
    witness = backup(store, path)
    for i, (tenant, scope) in enumerate([("other", "directory"), ("tenant", "other")]):
        other = Store(tmp_path / str(i), tenant, "work", ["east", "west"], scope=scope)
        with pytest.raises(ValueError):
            restore(other, path, target, witness, 1)
    with pytest.raises(ValueError):
        restore(store, path, target, witness, 0)
    with pytest.raises(ValueError):
        restore(store, path, target, "0" * 64, 1)
    path.write_bytes(b"broken")
    for digest in (witness, hashlib.sha256(path.read_bytes()).hexdigest()):
        with pytest.raises(ValueError):
            restore(store, path, target, digest, 1)
    assert not target.exists()


def test_no_overwrite_or_sidecars(store: Store, tmp_path: Path) -> None:
    path, target = tmp_path / "copy", tmp_path / "new"
    witness = backup(store, path)
    target.write_bytes(b"keep")
    with pytest.raises(ValueError):
        backup(store, target)
    with pytest.raises(ValueError):
        restore(store, path, target, witness, 1)
    assert target.read_bytes() == b"keep"
    (tmp_path / "newer-journal").symlink_to(target)
    with pytest.raises(ValueError):
        restore(store, path, tmp_path / "newer", witness, 1)
    assert not (tmp_path / "newer").exists()


def test_paths(store: Store, tmp_path: Path) -> None:
    path, target = tmp_path / "copy", tmp_path / "new"
    witness = backup(store, path)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(ValueError):
        restore(store, link, target, witness, 1)
    path.chmod(0o644)
    with pytest.raises(ValueError):
        restore(store, path, target, witness, 1)
    path.chmod(0o600)
    os.link(path, tmp_path / "hard")
    with pytest.raises(ValueError):
        restore(store, path, target, witness, 1)
    directory = tmp_path / "shared"
    directory.mkdir()
    directory.chmod(0o755)
    with pytest.raises(ValueError):
        backup(store, directory / "copy")
    assert not target.exists()


def test_snapshot_while_writer_uncommitted(store: Store, tmp_path: Path) -> None:
    path = tmp_path / "copy"
    before = store.read(1)
    with ThreadPoolExecutor(max_workers=1) as pool, closing(
        sqlite3.connect(store.path)
    ) as writer, writer:
        writer.execute("UPDATE state SET clock=2")
        witness = pool.submit(backup, store, path).result(timeout=10)
    assert store.read(0)["at"] == 2
    assert restore(store, path, tmp_path / "new", witness, 1).read(1) == before


def test_competing_publishers_one_winner(store: Store, tmp_path: Path) -> None:
    target = tmp_path / "same"
    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(backup, store, target) for _ in range(2)]
    winners = [a.result() for a in attempts if a.exception() is None]
    assert winners == [hashlib.sha256(target.read_bytes()).hexdigest()]
    assert sum(isinstance(a.exception(), ValueError) for a in attempts) == 1


def test_fresh_binding_old_observations_expire(store: Store, tmp_path: Path) -> None:
    path = tmp_path / "saved"
    witness = backup(store, path)
    scratch = Store(
        tmp_path / "scratch", "tenant", "work", ["east", "west"], scope="directory"
    )
    recovered = restore(scratch, path, tmp_path / "restored", witness, 86_400_000)
    state = recovered.read(0)
    assert state["at"] == 86_400_000
    assert state["clusters"][0]["points"] == []
    assert state["outbox"] == store.read(0)["outbox"]
    assert scratch.read(0)["outbox"] == []
