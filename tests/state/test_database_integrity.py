"""Durable version and transaction contracts for independent SQLite stores."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest

from maple.state.store import StateStore, StorageBackend


def _open(path: Path) -> StateStore:
    return StateStore(StorageBackend.DATABASE, config={"database_path": str(path)})


def test_missing_key_requires_zero_for_conditional_create(tmp_path: Path) -> None:
    store = _open(tmp_path / "state.db")
    rejected = store.set("k", "stale", expected_version=1)
    assert rejected.unwrap_err()["errorType"] == "VERSION_MISMATCH"
    assert store.get("k").unwrap() is None
    created = store.set("k", "first", expected_version=0).unwrap()
    assert created.version > 0
    duplicate = store.set("k", "duplicate", expected_version=0)
    assert duplicate.unwrap_err()["errorType"] == "VERSION_MISMATCH"
    assert store.get("k").unwrap() == "first"


def test_reopen_rejects_stale_set_and_delete(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    original = _open(path)
    first = original.set("k", "first", expected_version=0).unwrap()
    other = _open(path)
    second = other.set("k", "second", expected_version=first.version).unwrap()
    assert second.version > first.version
    stale = original.set("k", "stale", expected_version=first.version)
    assert stale.unwrap_err()["errorType"] == "VERSION_MISMATCH"
    deletion = original.delete("k", expected_version=first.version)
    assert deletion.unwrap_err()["errorType"] == "VERSION_MISMATCH"
    assert _open(path).get("k").unwrap() == "second"


def test_deleted_version_never_reused_after_reopen(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    version = _open(path).set("k", "old").unwrap().version
    assert _open(path).delete("k", expected_version=version).unwrap() is True
    assert _open(path).get("k").unwrap() is None
    recreated = _open(path).set("k", "new", expected_version=0).unwrap()
    assert recreated.version > version
    stale = _open(path).delete("k", expected_version=version)
    assert stale.unwrap_err()["errorType"] == "VERSION_MISMATCH"
    assert _open(path).get("k").unwrap() == "new"


def test_legacy_rows_seed_version_from_highest_entry(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE state_entries (
                key TEXT PRIMARY KEY, value TEXT NOT NULL, version INTEGER NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}', updated_at REAL NOT NULL
            );
            INSERT INTO state_entries VALUES
                ('a', '{"n": 4}', 71, '{"source":"old"}', 123.5),
                ('b', 'false', 3, '{}', 126.5);
        """)
    store = _open(path)
    assert store.get("a").unwrap() == {"n": 4}
    assert store.get("b").unwrap() is False
    changed = store.set("b", True, expected_version=3).unwrap()
    assert changed.version > 71
    assert _open(path).get("b").unwrap() is True
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "SELECT version, metadata, updated_at FROM state_entries WHERE key = 'a'"
        ).fetchone() == (71, '{"source":"old"}', 123.5)


@pytest.mark.parametrize("operation", ["set", "delete"])
def test_independent_writers_have_one_winner(tmp_path: Path, operation: str) -> None:
    path = tmp_path / "state.db"
    left, right = _open(path), _open(path)
    version = left.set("k", "initial").unwrap().version
    ready = Barrier(2, timeout=10)

    def compete() -> bool:
        ready.wait()
        if operation == "delete":
            deletion = right.delete("k", expected_version=version)
            if deletion.is_ok():
                assert deletion.unwrap() is True
                return True
            assert deletion.unwrap_err()["errorType"] == "VERSION_MISMATCH"
        else:
            update = right.set("k", "right", expected_version=version)
            if update.is_ok():
                return True
            assert update.unwrap_err()["errorType"] == "VERSION_MISMATCH"
        return False

    with ThreadPoolExecutor(max_workers=1) as pool:
        contender = pool.submit(compete)
        ready.wait()
        result = left.set("k", "left", expected_version=version)
        assert result.is_ok() != contender.result()
    if result.is_err():
        assert result.unwrap_err()["errorType"] == "VERSION_MISMATCH"
    other_value = None if operation == "delete" else "right"
    assert _open(path).get("k").unwrap() == ("left" if result.is_ok() else other_value)


def test_failed_write_rolls_back_row_and_version(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    store = _open(path)
    version = store.set("k", 1).unwrap().version
    # FAIL leaves the statement's changes pending until the caller rolls back.
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TRIGGER fail_insert AFTER INSERT ON state_entries
            WHEN NEW.value = '2' BEGIN SELECT RAISE(FAIL, 'injected'); END;
            CREATE TRIGGER fail_update AFTER UPDATE ON state_entries
            WHEN NEW.value = '2' BEGIN SELECT RAISE(FAIL, 'injected'); END;
        """)
    notifications: list[int] = []
    store.add_listener(lambda key, entry: notifications.append(entry.version))
    failed = store.set("k", 2, expected_version=version)
    assert failed.unwrap_err()["errorType"] == "DATABASE_WRITE_ERROR"
    assert notifications == []
    assert _open(path).get("k").unwrap() == 1
    committed = store.set("k", 3, expected_version=version).unwrap()
    assert committed.version == version + 1
    assert notifications == [committed.version]
    assert _open(path).get("k").unwrap() == 3


def test_clock_regression_rejected(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    store = _open(path)
    version = store.set("k", "first").unwrap().version
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE maple_state_clock SET revision=0 WHERE id=1")
    with pytest.raises(ValueError, match="clock"):
        _open(path)
    assert store.set("k", "lost", expected_version=version).is_err()
    assert store.get("k").unwrap() == "first"


def test_version_exhaustion_preserves_value(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    store = _open(path)
    store.set("k", "before").unwrap()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE maple_state_clock SET revision=? WHERE id=1", (2**63 - 1,))
    assert store.set("k", "after").is_err()
    assert _open(path).get("k").unwrap() == "before"


def test_live_clock_regression_blocks_unrelated_set_and_delete(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    store = _open(path)
    old = store.set("k", "before").unwrap().version
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE maple_state_clock SET revision=0 WHERE id=1")
    assert store.set("other", "after").is_err()
    assert store.delete("k", expected_version=old).is_err()
    assert store.get("k").unwrap() == "before"


def test_unexpected_trigger_mutation_rolled_back(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    store = _open(path)
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TRIGGER drift AFTER INSERT ON state_entries BEGIN
        UPDATE state_entries SET value='0' WHERE key=NEW.key; END""")
    assert store.set("k", 42).is_err()
    assert store.get("k").unwrap() is None


@pytest.mark.parametrize("clock", [1, 8])
def test_index_upgrade_is_atomic(tmp_path: Path, clock: int) -> None:
    path = tmp_path / "state.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(StateStore._ENTRIES)
        db.execute(StateStore._CLOCK)
        db.execute("INSERT INTO state_entries VALUES('k','42',5,'{}',1)")
        db.execute("INSERT INTO maple_state_clock VALUES(1,?)", (clock,))
        db.execute("PRAGMA user_version=1")
    if clock < 5:
        with pytest.raises(ValueError, match="clock"):
            _open(path)
    else:
        assert _open(path).set("k", 43, expected_version=5).unwrap().version == 9
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1 if clock < 5 else 2,)
        index = db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='state_revision'"
        ).fetchone()
        assert bool(index) == (clock >= 5)


@pytest.mark.parametrize("version", [0, 1])
def test_legacy_trigger_blocks_migration_without_changes(
    tmp_path: Path, version: int
) -> None:
    path = tmp_path / "state.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(StateStore._ENTRIES)
        db.execute("INSERT INTO state_entries VALUES('k','42',5,'{}',1)")
        if version:
            db.execute(StateStore._CLOCK)
            db.execute("INSERT INTO maple_state_clock VALUES(1,5)")
            db.execute("PRAGMA user_version=1")
        db.execute("""CREATE TRIGGER rewrite AFTER INSERT ON state_entries BEGIN
            UPDATE state_entries SET value='0' WHERE key=NEW.key; END""")
        before = list(db.iterdump())
    with pytest.raises(ValueError, match="trigger"):
        _open(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (version,)
        assert list(db.iterdump()) == before
