# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Admission, accounting and recovery with deterministic clocks."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any, cast

import pytest

from maple.connect.contract import ConnectError
from maple.connect.resilience import Guard, Limits


@pytest.mark.parametrize(
    "field,value",
    [
        ("calls", True),
        ("calls", 1.1),
        ("concurrency", 0),
        ("failures", -1),
        ("window", False),
        ("window", float("inf")),
        ("cooldown", float("nan")),
        ("cooldown", 0),
        ("window", 10**400),
    ],
)
def test_limits_reject_invalid_config(field: str, value: Any) -> None:
    with pytest.raises(ConnectError, match="^invalid$"):
        Limits(**{field: value})


def test_window_slides_and_only_admissions_spend_capacity() -> None:
    now = 0
    guard = Guard(Limits(calls=2, window=10, concurrency=1), lambda: now)
    first = guard.acquire()
    with pytest.raises(ConnectError, match="^busy$"):
        guard.acquire()
    guard.finish(first, "success")
    now = 3
    guard.finish(guard.acquire(), "cancelled")
    now = 9
    with pytest.raises(ConnectError, match="^rate_limited$"):
        guard.acquire()
    snapshot = guard.snapshot()
    assert json.loads(json.dumps(snapshot, allow_nan=False)) == snapshot
    assert snapshot["retry_after"] == 1
    assert snapshot["busy"] == snapshot["rate_limited"] == 1
    assert snapshot["successes"] == 1
    assert snapshot["failures"] == snapshot["in_flight"] == 0
    now = 10
    guard.finish(guard.acquire(), "success")
    assert guard.snapshot()["retry_after"] == 3
    now = 13
    assert guard.snapshot()["retry_after"] == 0


def test_invalid_finish_never_releases_capacity_or_counts_twice() -> None:
    guard = Guard(Limits())
    ticket = guard.acquire()
    foreign = Guard(Limits()).acquire()
    cases = [(ticket, "other"), (foreign, "success"), ([], "failed")]
    for invalid, outcome in cases:
        before = guard.snapshot()
        with pytest.raises(ConnectError, match="^invalid$"):
            guard.finish(invalid, outcome)
        assert guard.snapshot() == before
    guard.finish(ticket, "failed")
    with pytest.raises(ConnectError, match="^invalid$"):
        guard.finish(ticket, "success")
    assert guard.snapshot()["successes"] == 0
    assert guard.snapshot()["failures"] == 1


def test_consecutive_failures_and_exclusive_recovery() -> None:
    now = 0
    guard = Guard(Limits(failures=2, cooldown=5), lambda: now)
    late_success, late_failure = guard.acquire(), guard.acquire()
    for outcome in ("failed", "success", "failed", "cancelled"):
        guard.finish(guard.acquire(), outcome)
    assert guard.snapshot()["state"] == "closed"
    guard.finish(guard.acquire(), "failed")
    now = 4
    assert guard.snapshot()["state"] == "open"
    assert guard.snapshot()["retry_after"] == 1
    with pytest.raises(ConnectError, match="^circuit_open$"):
        guard.acquire()
    now = 5
    assert guard.snapshot()["state"] == "half_open"
    guard.finish(guard.acquire(), "cancelled")
    probe = guard.acquire()
    guard.finish(late_success, "success")
    with pytest.raises(ConnectError, match="^circuit_open$"):
        guard.acquire()
    guard.finish(probe, "failed")
    assert guard.snapshot()["retry_after"] == 5
    now = 10
    guard.finish(guard.acquire(), "success")
    guard.finish(late_failure, "failed")
    guard.finish(guard.acquire(), "failed")
    snapshot = guard.snapshot()
    assert snapshot["state"] == "closed"
    assert snapshot["successes"] == 3
    assert snapshot["failures"] == 6
    assert snapshot["circuit_open"] == 2
    assert snapshot["in_flight"] == 0


@pytest.mark.parametrize("recovering", [False, True])
def test_simultaneous_admissions_are_bounded(recovering: bool) -> None:
    now = 0
    guard = Guard(Limits(concurrency=3, failures=1), lambda: now)
    if recovering:
        guard.finish(guard.acquire(), "failed")
        now = 30
    barrier = Barrier(8)

    def attempt() -> object:
        barrier.wait(timeout=5)
        try:
            return guard.acquire()
        except ConnectError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(attempt) for _ in range(8)]
        results = [future.result(timeout=10) for future in futures]
    expected = 1 if recovering else 3
    code = "circuit_open" if recovering else "busy"
    assert results.count(code) == guard.snapshot()[code] == 8 - expected
    assert guard.snapshot()["in_flight"] == expected
    for ticket in results:
        if ticket != code:
            guard.finish(ticket, "success")
    assert guard.snapshot()["successes"] == expected
    assert guard.snapshot()["state"] == "closed"


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, 9, 10**500, None])
def test_clock_fault_cannot_skip_cooldown_or_leak(bad: Any) -> None:
    now: Any = 10

    def clock() -> float:
        if now is None:
            raise ValueError("private clock context")
        return cast(float, now)

    guard = Guard(Limits(failures=1, cooldown=5), clock)
    ticket = guard.acquire()
    now = bad
    with pytest.raises(ConnectError, match="^failed$") as error:
        guard.finish(ticket, "failed")
    assert error.value.__context__ is None
    for read in (guard.snapshot, guard.acquire):
        with pytest.raises(ConnectError, match="^failed$") as error:
            read()
        assert error.value.__context__ is None
    now = 90
    assert guard.snapshot()["retry_after"] == 5
    assert guard.snapshot()["in_flight"] == 0
    with pytest.raises(ConnectError, match="circuit_open"):
        guard.acquire()
    now = 95
    guard.finish(guard.acquire(), "success")
    assert guard.snapshot()["condition"] == "healthy"
