"""Exercise overlapping breaker calls without timing-based synchronization."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import Dict, NoReturn

import pytest

from maple.core.result import Result
from maple.error.circuit_breaker import CircuitBreaker


def test_probe_exception_reopens_and_releases_capacity() -> None:
    breaker = CircuitBreaker[str, Dict[str, object]](
        failure_threshold=1, reset_timeout=0
    )
    breaker.record_failure()
    failure = OSError("down")

    def fail() -> NoReturn:
        raise failure

    with pytest.raises(OSError) as raised:
        breaker.execute(fail)
    assert raised.value is failure
    assert breaker.is_open()
    assert breaker.half_open_calls == 0
    assert breaker.execute(lambda: Result.ok("recovered")).is_ok()
    assert breaker.is_closed()


def test_late_success_cannot_close_a_new_probe_window() -> None:
    breaker = CircuitBreaker[str, Dict[str, object]](
        failure_threshold=1, reset_timeout=0, half_open_max_calls=2
    )
    breaker.record_failure()
    started, release = Event(), Event()

    def slow_probe() -> Result[str, Dict[str, object]]:
        started.set()
        assert release.wait(5)
        return Result.ok("old")

    with ThreadPoolExecutor(max_workers=1) as pool:
        old = pool.submit(breaker.execute, slow_probe)
        try:
            assert started.wait(5)
            assert breaker.execute(lambda: Result.err({"errorType": "DOWN"})).is_err()
            assert breaker.is_open()
            assert breaker.should_allow()
            blocked = breaker.execute(lambda: pytest.fail("probe limit exceeded"))
            assert blocked.unwrap_err()["errorType"] == "CIRCUIT_HALF_OPEN"
        finally:
            release.set()
        assert old.result(timeout=5).unwrap() == "old"

    assert breaker.is_half_open()
    assert breaker.half_open_calls == 1
    breaker.record_success()
    assert breaker.is_closed()


def test_reset_invalidates_in_flight_failure() -> None:
    breaker = CircuitBreaker[str, Dict[str, object]](failure_threshold=1)

    def reset_then_fail() -> Result[str, Dict[str, object]]:
        breaker.reset()
        return Result.err({"errorType": "LATE"})

    assert breaker.execute(reset_then_fail).unwrap_err()["errorType"] == "LATE"
    assert breaker.is_closed()
    assert breaker.failure_count == 0
    assert breaker.last_failure_time == 0


def test_success_waits_for_other_probe_before_recovery() -> None:
    breaker = CircuitBreaker[str, Dict[str, object]](
        failure_threshold=1, reset_timeout=0, half_open_max_calls=2
    )
    breaker.record_failure()

    def outer_probe() -> Result[str, Dict[str, object]]:
        assert breaker.execute(lambda: Result.ok("ok")).is_ok()
        assert breaker.is_half_open()
        return Result.err({"errorType": "DOWN"})

    assert breaker.execute(outer_probe).is_err()
    assert breaker.is_open()
