"""Exercise the ledger on real files, including independent concurrent clients."""

from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from itertools import repeat
from pathlib import Path
from threading import Barrier
from typing import Any

import pytest

from maple.observe.contract import Event
from maple.observe.ledger import Ledger

ONE = Event("tenant", "p", "one", "trace", 10, "agent", "ok", "agent")
TWO = replace(ONE, event_id="two", timestamp_ms=20)


def test_platform_boundary(tmp_path: Path) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError, match="POSIX"):
            Ledger(tmp_path / "db", "tenant")
    else:
        assert Ledger(tmp_path / "db", "tenant").tenant == "tenant"


@pytest.fixture
def db(tmp_path: Path) -> Path:
    if os.name != "posix":
        pytest.skip("requires POSIX private storage")
    return tmp_path / "db"


def test_conflict_and_invalid_batch_leave_no_partial_rows(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    assert ledger.append([ONE, ONE]) == 1
    before = db.read_bytes()
    for batch in (
        [],
        [TWO, replace(ONE, status="error")],
        [TWO, replace(TWO, timestamp_ms=21)],
        [TWO, replace(ONE, tenant="other")],
        repeat(TWO, 1001),
    ):
        with pytest.raises(ValueError):
            ledger.append(batch)
        assert db.read_bytes() == before
    assert Ledger(db, "tenant").append(repeat(ONE, 1000)) == 0
    with pytest.raises(ValueError):
        Ledger(db, "other")
    assert ledger.read() == [ONE]


def test_capacity_survives_reopen_and_failed_append(db: Path) -> None:
    ledger = Ledger(db, "tenant", capacity=1)
    with pytest.raises(ValueError):
        ledger.append([ONE, TWO])
    assert ledger.read() == []
    assert ledger.append([ONE]) == 1
    assert ledger.append([ONE]) == 0
    with pytest.raises(ValueError):
        Ledger(db, "tenant").append([TWO])
    assert ledger.read() == [ONE]


def test_half_open_window_and_order(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    other = replace(ONE, producer="a")
    last = replace(ONE, event_id="z")
    assert ledger.append([TWO, last, ONE, other]) == 4
    assert ledger.read(10, 20) == [other, ONE, last]
    assert ledger.read(20) == [TWO]
    assert ledger.read(10, 10) == []


def test_prune_floor_durable_monotone_and_atomic(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    ledger.append([ONE, TWO])
    assert ledger.prune(15) == 1
    assert ledger.read() == [ONE, TWO]
    assert ledger.floor_ms == 0
    assert ledger.prune(15, confirm=True) == 1
    assert ledger.prune(20, confirm=True) == 0
    assert ledger.prune(5, confirm=True) == 0
    reopened = Ledger(db, "tenant")
    assert reopened.floor_ms == 20
    with pytest.raises(ValueError):
        reopened.append([replace(TWO, event_id="new"), ONE])
    assert reopened.read() == [TWO]
    assert reopened.append([TWO]) == 0


def test_backup_restores_floor_and_cannot_overwrite(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    ledger.append([ONE, TWO])
    ledger.prune(15, confirm=True)
    copy = db.with_name("snapshot")
    ledger.backup(copy)
    assert copy.stat().st_mode & 0o777 == 0o600
    ledger.prune(21, confirm=True)
    with pytest.raises(ValueError):
        ledger.backup(copy)
    restored = Ledger(copy, "tenant")
    assert restored.read() == [TWO]
    assert restored.floor_ms == 15
    with pytest.raises(ValueError):
        restored.append([ONE])


def test_bad_arguments_fail_closed(db: Path) -> None:
    for capacity in (0, True, 100001):
        with pytest.raises(ValueError):
            Ledger(db, "tenant", capacity=capacity)
    with pytest.raises(ValueError):
        Ledger(db, "../invalid")
    assert not db.exists()
    ledger = Ledger(db, "tenant")
    ledger.append([ONE])
    for bound in (-1, True, 253402300800001):
        with pytest.raises(ValueError):
            ledger.prune(bound, confirm=True)
        with pytest.raises(ValueError):
            ledger.read(end_ms=bound)
    with pytest.raises(ValueError):
        ledger.read(10, 9)
    invalid_flag: Any = 1
    with pytest.raises(ValueError):
        ledger.prune(20, confirm=invalid_flag)
    assert ledger.read() == [ONE]


def test_permissions_checked_on_use(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    assert db.stat().st_mode & 0o777 == 0o600
    alias = db.with_name("alias")
    alias.symlink_to(db)
    with pytest.raises(ValueError):
        Ledger(alias, "tenant")
    with pytest.raises(ValueError):
        ledger.backup(alias)
    db.chmod(0o644)
    with pytest.raises(ValueError):
        ledger.read()
    public = db.with_name("shared")
    public.mkdir()
    public.chmod(0o755)
    with pytest.raises(ValueError):
        Ledger(public / "new", "tenant")
    assert not (public / "new").exists()


def test_storage_fault_rolls_back_prune(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    ledger.append([ONE, TWO])
    with closing(sqlite3.connect(db)) as conn:
        conn.execute(
            "CREATE TRIGGER fault BEFORE DELETE ON events "
            "BEGIN SELECT RAISE(ABORT, 'sensitive'); END"
        )
    with pytest.raises(ValueError) as error:
        ledger.prune(20, confirm=True)
    assert "sensitive" not in str(error.value)
    assert ledger.floor_ms == 0
    assert ledger.read() == [ONE, TWO]


def test_concurrent_init_dedupe_and_capacity(db: Path) -> None:
    barrier = Barrier(8, timeout=10)

    def write(index: int) -> int:
        barrier.wait()
        ledger = Ledger(db, "tenant", capacity=2)
        inserted = ledger.append([ONE])
        try:
            return inserted + ledger.append([replace(TWO, event_id=str(index))])
        except ValueError as exc:
            assert "capacity" in str(exc)
            return inserted

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(write, range(8))) == 2
    rows = Ledger(db, "tenant").read()
    assert len(rows) == 2
    assert rows[0] == ONE


def test_prune_racing_append_cannot_reintroduce_expired_rows(db: Path) -> None:
    ledger = Ledger(db, "tenant")
    barrier = Barrier(2, timeout=10)

    def append() -> int:
        barrier.wait()
        try:
            return ledger.append([ONE, TWO])
        except ValueError as exc:
            assert "floor" in str(exc)
            return 0

    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(append)
        barrier.wait()
        deleted = ledger.prune(20, confirm=True)
        added = future.result()
    assert (added, deleted) in ((2, 1), (0, 0))
    assert ledger.read() == ([TWO] if added else [])
    assert Ledger(db, "tenant").floor_ms == 20


def test_empty_restore_never_reinitializes(db: Path) -> None:
    db.touch(mode=0o600)
    for tenant in ("other", "tenant"):
        with pytest.raises(ValueError):
            Ledger(db, tenant)
        assert db.read_bytes() == b""
