"""A host shares one tenant capacity across its operations boundaries."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest

from maple.operations.quota import Quota
from maple.operations.runtime import (
    Boundary,
    Failure,
    TenantCapacity,
    _limited_boundary,
)


def rejected(boundary: Boundary, cost: int = 1) -> Failure:
    with pytest.raises(Failure) as caught:
        boundary.call("agent", "other", lambda: pytest.fail("dispatched"), cost=cost)
    return caught.value


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, 2**31])
def test_invalid_limit(limit: int) -> None:
    with pytest.raises(ValueError):
        TenantCapacity(limit)


def test_weighted_concurrent_requests_share_only_host_tenant() -> None:
    capacity = TenantCapacity(3)
    first = Boundary("blue", tenant_capacity=capacity)
    second = Boundary("blue", tenant_capacity=capacity)
    green = Boundary("green", tenant_capacity=capacity)
    entered, finish = Event(), Event()

    def hold() -> bool:
        entered.set()
        return finish.wait(5)

    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(first.call, "workflow", "worker", hold, cost=2)
        try:
            assert entered.wait(2)
            failure = rejected(second, 2)
            assert failure.status == 429 and failure.error["retryable"]
            assert failure.error["retry_after_seconds"] is None
            with second.request("agent") as request:
                assert request.admit("other")
                assert rejected(first).status == 429
                assert green.call("agent", "other", lambda: 1, cost=3) == 1
            assert rejected(second, 2).status == 429
        finally:
            finish.set()
        assert pending.result(timeout=5)
    assert second.call("agent", "other", lambda: 1, cost=3) == 1
    assert first.health.snapshot()["active"] == second.health.snapshot()["active"] == 0


def test_health_concurrency_and_rate_are_independent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tmp_path.chmod(0o700)
    monkeypatch.setattr("maple.operations.quota.time", lambda: 100)
    quota = Quota(tmp_path / "quota.db", {"tenant": 2})
    capacity = TenantCapacity(2)
    limited = Boundary("blue", tenant_capacity=capacity, quota=quota, max_active=1)
    peer = Boundary("blue", tenant_capacity=capacity)
    limited.health.dependency("db", False)
    assert rejected(limited).status == 503
    limited.health.dependency("db", True)
    with peer.request("agent") as request:
        assert request.admit("worker", 2)
        assert rejected(limited).status == 429
    assert limited.call("agent", "worker", lambda: 1, cost=2) == 1
    failure = rejected(limited)
    assert failure.status == 429 and failure.error["retry_after_seconds"] == 20
    assert peer.call("agent", "worker", lambda: 1, cost=2) == 1
    assert limited.health.snapshot()["active"] == 0


def test_impossible_cost_failure_and_interruption_leave_full_capacity() -> None:
    limited = Boundary("blue", tenant_capacity=TenantCapacity(2), max_active=1)
    failure = rejected(limited, 3)
    assert failure.status == 400 and not failure.error["retryable"]

    def fail() -> None:
        raise TimeoutError

    with pytest.raises(Failure) as caught:
        limited.call("agent", "worker", fail, cost=2)
    assert caught.value.status == 504 and not caught.value.error["retryable"]
    with pytest.raises(KeyboardInterrupt), limited.request("agent") as request:
        assert request.admit("worker", 2)
        raise KeyboardInterrupt
    assert limited.call("agent", "worker", lambda: 1, cost=2) == 1


def test_expired_request_cannot_reserve_capacity() -> None:
    limited = Boundary("blue", tenant_capacity=TenantCapacity(1))
    with limited.request("agent") as unused:
        unused.headers(401)
    with pytest.raises(RuntimeError):
        unused.admit("worker")
    assert limited.call("agent", "worker", lambda: 1) == 1


@pytest.mark.parametrize("capacity", [None, 1])
def test_invalid_capacity_fails_closed(capacity: TenantCapacity) -> None:
    with pytest.raises(ValueError):
        _limited_boundary("blue", capacity)


def test_boundary_validates_shared_capacity() -> None:
    with pytest.raises(ValueError, match="invalid tenant capacity"):
        Boundary("blue", tenant_capacity=1)  # type: ignore[arg-type]
    assert Boundary("blue", tenant_capacity=None).call("agent", "a", lambda: 42) == 42
