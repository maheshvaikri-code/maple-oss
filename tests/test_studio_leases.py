"""Independent connections contend for one local scheduling authority."""

from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event

import pytest

from tools import _studio_leases as leases
from tools._studio_leases import Ledger

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Private POSIX directory")
A, B = "a" * 32, "b" * 32


@pytest.fixture
def path(tmp_path: Path) -> Path:
    tmp_path.chmod(0o700)
    return tmp_path / "leases.db"


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    seconds = [100]
    monkeypatch.setattr(leases, "time_ns", lambda: seconds[0] * 10**9)
    return seconds


def test_takeover_and_restart(path: Path, clock: list[int]) -> None:
    first = Ledger(path)
    assert first.read() == (0, None)
    assert first.acquire(A, 2) == 1
    clock[0] += 1
    assert first.acquire(A, 2) == 1
    state = {"tasks": [1, None, "å", False]}
    assert first.write(A, 1, 0, state) == 1
    second = Ledger(path)
    clock[0] += 1
    with pytest.raises(RuntimeError):
        second.acquire(B, 1)
    with pytest.raises(RuntimeError):
        second.write(B, 1, 1, {})
    clock[0] += 1
    with pytest.raises(RuntimeError):
        first.write(A, 1, 1, {})
    assert second.acquire(A, 1) == 2
    with pytest.raises(RuntimeError):
        first.write(A, 1, 1, {})
    clock[0] += 1
    assert second.acquire(B, 60) == 3
    with pytest.raises(RuntimeError):
        first.write(A, 2, 1, {})
    assert second.read() == (1, state)
    assert second.write(B, 3, 1, {}) == 2
    assert first.read() == (2, {})


def test_backward_clock(path: Path, clock: list[int]) -> None:
    ledger = Ledger(path)
    ledger.acquire(A, 60)
    clock[0] += 5
    assert ledger.write(A, 1, 0, {}) == 1
    clock[0] -= 1
    with pytest.raises(RuntimeError):
        ledger.acquire(A, 1)
    with pytest.raises(RuntimeError):
        ledger.write(A, 1, 1, {"late": True})
    with pytest.raises(RuntimeError):
        ledger.read()
    clock[0] += 1
    assert Ledger(path).read() == (1, {})


def test_racing_controllers_and_plans(path: Path) -> None:
    gate = Barrier(2, timeout=5)

    def compete(owner: str) -> bool:
        gate.wait()
        try:
            Ledger(path).acquire(owner, 60)
        except RuntimeError:
            return False
        return True

    with ThreadPoolExecutor(2) as pool:
        winners = list(pool.map(compete, (A, B)))
        assert sum(winners) == 1
        owner = (A, B)[winners.index(True)]

        def write(value: int) -> bool:
            ledger = Ledger(path)
            rev, _ = ledger.read()
            gate.wait()
            try:
                ledger.write(owner, 1, rev, {"value": value})
            except RuntimeError:
                return False
            return True

        winners = list(pool.map(write, range(2)))
        assert sum(winners) == 1
        assert Ledger(path).read() == (1, {"value": winners.index(True)})


def test_lease_expires_while_waiting_for_lock(
    path: Path, clock: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = Ledger(path)
    ledger.acquire(A, 1)
    waiting = Event()
    connect = sqlite3.connect

    def traced(database: str, *, uri: bool) -> sqlite3.Connection:
        db = connect(database, uri=uri)
        db.set_trace_callback(
            lambda sql: waiting.set() if sql == "BEGIN IMMEDIATE" else None
        )
        return db

    lock = connect(path)
    monkeypatch.setattr(sqlite3, "connect", traced)
    with ThreadPoolExecutor(1) as pool:
        try:
            lock.execute("BEGIN IMMEDIATE")
            result = pool.submit(ledger.write, A, 1, 0, {})
            assert waiting.wait(3)
            clock[0] += 1
        finally:
            lock.close()
        with pytest.raises(RuntimeError):
            result.result()
    assert ledger.read() == (0, None)


def test_invalid_inputs_and_size_limit(path: Path) -> None:
    ledger = Ledger(path)
    for owner in ("", A.upper(), A[:-1], "z" * 32):
        with pytest.raises(ValueError):
            ledger.acquire(owner, 1)
    for ttl in (True, 0, 61):
        with pytest.raises(ValueError):
            ledger.acquire(A, ttl)
    assert ledger.acquire(A, 60) == 1
    for epoch, rev in ((True, 0), (1, False), (0, 0), (1, -1)):
        with pytest.raises(ValueError):
            ledger.write(A, epoch, rev, {})
    limit = "x" * (256 * 1024 - len('{"x":""}'))
    cycle: dict = {}
    cycle["x"] = cycle
    for bad in (
        cycle,
        {1: 2},
        {"x": ()},
        {"x": 1.0},
        {"x": float("nan")},
        {"x": "\ud800"},
        {"x": limit + "x"},
    ):
        with pytest.raises(ValueError):
            ledger.write(A, 1, 0, bad)
    assert ledger.read() == (0, None)
    assert ledger.write(A, 1, 0, {"x": limit}) == 1
    assert Ledger(path).read() == (1, {"x": limit})


def test_private_storage(path: Path) -> None:
    path.parent.chmod(0o755)
    with pytest.raises(ValueError):
        Ledger(path)
    assert not path.exists()
    path.parent.chmod(0o700)
    ledger = Ledger(path)
    assert path.stat().st_mode & 0o777 == 0o600
    link = path.with_suffix(".link")
    link.symlink_to(path)
    with pytest.raises(ValueError):
        Ledger(link)
    path.chmod(0o644)
    with pytest.raises(ValueError):
        ledger.read()
    path.chmod(0o600)
    os.link(path, path.with_suffix(".hard"))
    with pytest.raises(ValueError):
        Ledger(path)


def test_dangerous_sidecar_and_lost_file(path: Path) -> None:
    ledger = Ledger(path)
    Path(str(path) + "-journal").symlink_to(path)
    with pytest.raises(ValueError):
        ledger.acquire(A, 1)
    path.rename(path.with_suffix(".saved"))
    with pytest.raises(ValueError):
        ledger.read()
    assert not path.exists()


def test_corrupt_snapshot_prevents_takeover(path: Path, clock: list[int]) -> None:
    ledger = Ledger(path)
    ledger.acquire(A, 1)
    ledger.write(A, 1, 0, {})
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("UPDATE ledger SET snapshot=? WHERE id=1", (b'{"a":1,"a":2}',))
    finally:
        db.close()
    clock[0] += 1
    with pytest.raises(ValueError):
        ledger.acquire(B, 1)
    with pytest.raises(ValueError):
        Ledger(path)


def test_reject_reserved_sqlite_sidecar_name(path: Path) -> None:
    with pytest.raises(ValueError):
        Ledger(Path(str(path) + "-wal"))
