# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Admission and incident report boundaries."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from maple.operations.health import Health
from maple.operations.report import render, report


def test_health_dependency_failure_blocks_admission_until_recovery() -> None:
    health = Health(max_active=1)
    health.dependency("db", False)
    health.dependency("broker", True)
    health.snapshot()["dependencies"]["db"] = True
    assert not health.snapshot()["ready"]
    assert not health.enter()
    health.dependency("db", True)
    assert health.enter()
    assert not health.snapshot()["ready"]
    assert not health.enter()
    health.leave()
    assert health.snapshot()["ready"]
    with pytest.raises(RuntimeError):
        health.leave()
    assert health.snapshot()["active"] == 0


def test_health_concurrent_admission_and_permanent_drain() -> None:
    health = Health(3)
    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(lambda _: health.enter(), range(100))) == 3
        assert not health.drain(0)
        assert health.snapshot()["draining"]
        done = pool.submit(health.drain, 2)
        health.leave()
        assert not health.enter()
        assert not done.done()
        health.leave()
        health.leave()
        assert done.result(timeout=3)
    assert health.drain(0)
    assert not health.enter()


def test_health_rejects_invalid_configuration_before_changes() -> None:
    for limit in (0, -1, True):
        with pytest.raises(ValueError):
            Health(limit)
    health = Health()
    for timeout in (-1, float("inf"), float("nan"), True):
        with pytest.raises(ValueError):
            health.drain(timeout)
    with pytest.raises(ValueError):
        health.dependency("db\n", True)
    for i in range(64):
        health.dependency(f"db{i}", True)
    with pytest.raises(ValueError):
        health.dependency("extra", True)
    assert health.enter()


def _event(status: int, component: str = "run", key: str = "a") -> dict:
    return dict(
        request_id=key * 32,
        trace_id="b" * 32,
        status=status,
        duration_ms=14,
        component=component,
        timestamp_ms=1000,
    )


def test_report_accounts_for_budget_exactly_and_isolates_lookup() -> None:
    events = [_event(400)] * 99 + [_event(429), _event(599, "web", "c")]
    data = report(events, request_id="c" * 32)
    assert data["events"] == events[-1:]
    assert data["total"] == 101
    run = data["components"]["run"]
    assert run["requests"] == 100 and run["failures"] == 1
    assert run["availability"] == 0.99 and run["budget_remaining"] == 0
    assert run["severity"] == "SEV3"
    web = data["components"]["web"]
    assert web["severity"] == "SEV1" and web["budget_remaining"] == -1
    assert "Page" in web["escalation"]
    data["events"][0]["status"] = 200
    assert events[-1]["status"] == 599
    page = render(events, request_id="c" * 32)
    assert "a" * 32 not in page and "c" * 32 in page
    assert "b" * 32 in page and "SEV1" in page
    assert "<script" not in page and "https:" not in page
    assert '<html lang="en">' in page and '<th scope="col">' in page


def test_report_fractional_target_and_degraded_service() -> None:
    events = [_event(204)] * 10
    clean = report(events, 0.9)["components"]["run"]
    assert clean["severity"] == "OK" and clean["budget_remaining"] == 1
    degraded = report(events + [_event(500), _event(503)], 0.9)
    assert degraded["components"]["run"]["severity"] == "SEV2"


def test_report_empty_and_no_match_are_distinct() -> None:
    assert report([])["components"] == {}
    assert "No data" in render([])
    assert "No matching" in render([_event(200)], request_id="d" * 32)


def test_report_rejects_malformed_data_even_outside_filter() -> None:
    for target in (0, -1, 1.1, float("nan"), True):
        with pytest.raises(ValueError):
            report([], target)
    with pytest.raises(ValueError):
        render([], request_id="<script>")
    with pytest.raises(ValueError):
        render([_event(500, "<script>")], request_id="c" * 32)
    with pytest.raises(ValueError):
        render([dict(_event(500), payload="secret")])
