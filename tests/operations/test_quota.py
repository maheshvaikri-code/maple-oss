# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Admission invariants across processes, clock changes and store faults."""

from __future__ import annotations

import multiprocessing
import os
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from pathlib import Path
from typing import Protocol
from unittest.mock import patch

import pytest

from maple.operations import quota
from maple.operations.quota import Quota, QuotaError


@pytest.fixture
def path(tmp_path: Path) -> Path:
    tmp_path.chmod(0o700)
    return tmp_path / "quota.db"


@pytest.mark.parametrize("failure", ["RAISE(ABORT, 'io')", "RAISE(IGNORE)"])
def test_partial_write_rolls_back(path: Path, failure: str) -> None:
    budget = Quota(path, {"actor": 1, "tenant": 1})
    with closing(sqlite3.connect(path)) as db:
        db.execute(f"""CREATE TRIGGER interrupt BEFORE INSERT ON usage
               WHEN NEW.scope = 'tenant'
               BEGIN SELECT {failure}; END""")
        scopes = {"actor": "one", "tenant": "blue"}
        with pytest.raises(QuotaError):
            budget.consume(scopes)
        assert db.execute("SELECT count(*) FROM usage").fetchone() == (0,)
        db.execute("DROP TRIGGER interrupt")
        assert budget.consume(scopes) == 0


def test_creation_failure_leaves_no_file(path: Path) -> None:
    with patch.object(sqlite3, "connect", side_effect=sqlite3.Error):
        with pytest.raises(QuotaError):
            Quota(path, {"actor": 1})
    assert not path.exists()


def test_store_loss_and_replacement_fail_closed(path: Path) -> None:
    budget = Quota(path, {"service": 1})
    path.rename(path.with_suffix(".backup"))
    with pytest.raises(QuotaError):
        budget.consume({"service": "run"})
    assert not path.exists()
    Quota(path, {"service": 1})
    with pytest.raises(QuotaError):
        budget.consume({"service": "run"})
    path.write_bytes(b"corrupt")
    with pytest.raises(QuotaError):
        Quota(path, {"service": 1})
    assert path.read_bytes() == b"corrupt"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_unsafe_storage(path: Path) -> None:
    budget = Quota(path, {"actor": 1})
    assert path.stat().st_mode & 0o777 == 0o600
    path.chmod(0o644)
    with pytest.raises(QuotaError):
        budget.consume({"actor": "one"})
    path.chmod(0o600)
    link = path.with_suffix(".link")
    link.symlink_to(path)
    with pytest.raises(QuotaError):
        Quota(link, {"actor": 1})
    path.parent.chmod(0o755)
    with pytest.raises(QuotaError):
        Quota(path, {"actor": 1})


def test_weighted_scopes_restart_and_rollback(path: Path) -> None:
    alice = {"service": "api", "actor": "a"}
    bob = dict(alice, actor="b")
    with patch.object(quota, "time", return_value=125) as now:
        budget = Quota(path, {"service": 5, "actor": 3})
        assert budget.consume(alice, 3) == 0
        assert budget.consume(alice) == 55
        budget = Quota(path, {"actor": 3, "service": 5})
        assert budget.consume(bob, 2) == 0
        now.return_value = 179
        assert budget.consume(bob) == 1
        now.return_value = 170
        with pytest.raises(QuotaError):
            budget.consume(bob)
        now.return_value = 180
        assert budget.consume(bob, 3) == 0
        now.return_value = 120
        with pytest.raises(QuotaError):
            Quota(path, {"service": 5, "actor": 3})


def test_mismatched_policy_and_invalid_input(path: Path) -> None:
    for invalid in (True, 0, -1, 2**31):
        with pytest.raises(ValueError):
            Quota(path, {"actor": invalid})
        with pytest.raises(ValueError):
            Quota(path, {"actor": 2}, invalid)
    for limits in ({}, {"": 2}, {str(i): 1 for i in range(17)}):
        with pytest.raises(ValueError):
            Quota(path, limits)
    assert not path.exists()
    limits = {"actor": 2}
    budget = Quota(path, limits)
    budget.limits["actor"] = 4
    limits["actor"] = 3
    assert budget.limits == {"actor": 2}
    before = path.read_bytes()
    with pytest.raises(QuotaError):
        Quota(path, limits)
    with pytest.raises(QuotaError):
        Quota(path, {"actor": 2}, 1)
    for label in ("", "x\n", "space here", "á", "x" * 129):
        with pytest.raises(ValueError):
            budget.consume({"actor": label})
    for scopes in ({}, {"actor": "x", "other": "y"}, {"other": "x"}):
        with pytest.raises(ValueError):
            budget.consume(scopes)
    for cost in (True, 0, -1, 2**31):
        with pytest.raises(ValueError):
            budget.consume({"actor": "x"}, cost)
    assert before == path.read_bytes()


def test_capacity_recycled_only_after_window(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(quota, "_CAPACITY", 2)
    with patch.object(quota, "time", return_value=1) as now:
        budget = Quota(path, {"actor": 2})
        assert budget.consume({"actor": "a"}) == 0
        assert budget.consume({"actor": "b"}) == 0
        assert budget.consume({"actor": "c"}) == 59
        assert budget.consume({"actor": "a"}) == 0
        now.return_value = 60
        assert budget.consume({"actor": "c"}) == 0


class _Barrier(Protocol):
    def wait(self, timeout: float) -> int: ...


def _compete(path: Path, barrier: _Barrier) -> int:
    with patch.object(quota, "time", return_value=10):
        budget = Quota(path, {"tenant": 17})
        barrier.wait(15)
        return sum(budget.consume({"tenant": "x"}, 2) == 0 for _ in range(8))


def test_process_contention(path: Path) -> None:
    context = multiprocessing.get_context("spawn")
    with context.Manager() as manager, ProcessPoolExecutor(
        max_workers=3, mp_context=context
    ) as pool:
        barrier = manager.Barrier(3)
        jobs = [pool.submit(_compete, path, barrier) for _ in range(3)]
        assert sum(job.result(timeout=30) for job in jobs) == 8


@pytest.mark.parametrize(
    "trigger,second",
    [
        ("UPDATE OF entries ON state", 59),
        ("UPDATE OF last_seen ON state", 60),
        ("DELETE ON usage", 60),
    ],
)
def test_silent_metadata_failure_rolls_back(
    path: Path, trigger: str, second: int
) -> None:
    with patch.object(quota, "time", return_value=59) as clock:
        budget = Quota(path, {"actor": 1})
        assert budget.consume({"actor": "original"}) == 0
        with closing(sqlite3.connect(path)) as db:
            db.execute(
                f"CREATE TRIGGER interrupt BEFORE {trigger} BEGIN SELECT RAISE(IGNORE); END"
            )
            clock.return_value = second
            for _ in range(2):
                with pytest.raises(QuotaError):
                    budget.consume({"actor": "next"})
            assert db.execute("SELECT last_seen, entries FROM state").fetchall() == [
                (59, 1)
            ]
            assert db.execute("SELECT label FROM usage").fetchall() == [("original",)]
