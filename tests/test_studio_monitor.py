"""Real read grants and controlled source failures in Studio operations."""

from __future__ import annotations

import json
import os
import sys
from contextlib import ExitStack
from dataclasses import replace
from threading import Event
from unittest.mock import Mock, patch

import pytest

from maple.durable import Database, DurableError
from tests.studio_lab import TENANT, WORKSPACE, prepare
from tests.test_studio_shared import cluster as cluster
from tools import _studio_monitor as monitor

_DB = Database("reader", "database", unix_sock="/unused")


def _status(sample: dict, name: str) -> dict:
    return dict(next(s for s in sample["sources"] if s["name"] == name))


def _alerts(sample: dict) -> dict[str, str]:
    return {a["code"]: a["severity"] for a in sample["incidents"]}


def _usage(errors: int = 0, used: int = 0) -> dict:
    return dict(errors=errors, used=used, capacity=100)


@pytest.fixture
def healthy(monkeypatch: pytest.MonkeyPatch) -> Mock:
    read = Mock(
        return_value=dict(
            agents=1, active=1, queued=0, needs_reconciliation=0, failed=0
        )
    )
    monkeypatch.setattr(monitor, "_runtime", read)
    monkeypatch.setattr(monitor.PolicyAuthority, "report", lambda self: {})
    return read


def test_read_retry_and_recovery(healthy: Mock) -> None:
    observe = Mock(side_effect=[ConnectionResetError("private"), _usage()])
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE, observe)
    with patch.object(monitor, "sleep") as delay:
        sample = m.sample()
    assert observe.call_count == 2 and delay.call_count == 1
    assert _status(sample, "observe")["status"] == "recovered"
    assert _status(sample, "observe")["retries"] == 1
    assert sample["observe"] == _usage() and not sample["incidents"]
    assert healthy.call_count == 1 and sample["nodes"] == {}


@pytest.mark.parametrize(
    "error",
    [
        PermissionError("private"),
        ValueError("private"),
        DurableError("FORBIDDEN"),
        DurableError("DATABASE_UNAVAILABLE"),
    ],
)
def test_no_retry_or_error_leak(healthy: Mock, error: Exception) -> None:
    healthy.side_effect = error
    sample = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE).sample()
    assert healthy.call_count == 1 and sample["runtime"] is None
    assert _status(sample, "runtime")["status"] == "unavailable"
    assert _status(sample, "runtime")["retries"] == 0
    assert _status(sample, "observe")["status"] == "disabled"
    assert sample["nodes"] == {}
    assert "private" not in json.dumps(sample)


def test_pruning_cannot_resolve_errors(healthy: Mock) -> None:
    observe = Mock(return_value=_usage(1, 10))
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE, observe)
    try:
        assert _alerts(m.sample())["observe.errors"] == "warning"
        observe.return_value = dict(_usage(0, 10), partial=True)
        assert _alerts(m.sample())["observe.errors"] == "warning"
        observe.return_value = dict(_usage(0, 10), partial=False)
        assert _alerts(m.sample())["observe.errors"] == "resolved"
    finally:
        m.close()


def test_escalation_and_unavailable_are_independent(
    healthy: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 100.0
    monkeypatch.setattr(monitor, "monotonic", lambda: now)
    observe = Mock(return_value=_usage(1, 80))
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE, observe)
    first = m.sample()
    assert _alerts(first) == {
        "observe.errors": "warning",
        "observe.capacity": "warning",
    }
    now += 59.999
    assert _alerts(m.sample())["observe.errors"] == "warning"
    now += 0.001
    assert _alerts(m.sample())["observe.errors"] == "critical"
    observe.side_effect = ValueError("private")
    outage = m.sample()
    assert _alerts(outage)["observe.errors"] == "critical"
    assert _alerts(outage)["observe.unavailable"] == "warning"
    now += 4.99
    assert _status(m.sample(), "observe")["latency_ms"] is None
    assert observe.call_count == 4
    now += 0.01
    observe.side_effect = None
    observe.return_value = _usage(0, 79)
    recovered = m.sample()
    assert _status(recovered, "observe")["status"] == "recovered"
    assert list(_alerts(recovered).values()) == ["resolved"] * 3
    assert _status(m.sample(), "observe")["status"] == "ok"
    assert first["incidents"][0]["severity"] == "warning"


def test_capacity_and_runtime_conditions(healthy: Mock) -> None:
    healthy.return_value.update(active=0, queued=3, needs_reconciliation=1, failed=1)
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE, lambda _: _usage(0, 100))
    active = _alerts(m.sample())
    assert active["runtime.queue"] == active["runtime.reconciliation"] == "critical"
    assert active["runtime.failed"] == active["runtime.expired"] == "warning"
    assert active["observe.capacity"] == "critical"
    for i in range(50):
        healthy.return_value.update(failed=i % 2)
        sample = m.sample()
    assert sum(row["severity"] == "resolved" for row in sample["incidents"]) <= 20


def test_slow_source_no_duplicate_work(
    healthy: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor, "_BUDGET", 0.2)
    gate = Event()

    def wait(_: int) -> dict:
        gate.wait(timeout=3)
        return _usage()

    observe = Mock(side_effect=wait)
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE, observe)
    try:
        sample = m.sample()
        assert sample["runtime"] and sample["observe"] is None
        assert m.sample()["observe"] is None and observe.call_count == 1
    finally:
        gate.set()


@pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Studio integration requires POSIX and Python 3.11+",
)
def test_scoped_postgres(cluster: Database) -> None:
    with ExitStack() as stack:
        runtime = prepare(cluster, stack)
        reporting = replace(cluster, user="reporter")
        sample = monitor.Monitor(runtime, reporting, TENANT, WORKSPACE).sample()
        assert sample["runtime"]["active"] == sample["runtime"]["agents"] == 4
        assert sample["runtime"]["succeeded"] == 1
        assert sample["runtime"]["running"] + sample["runtime"]["queued"] == 3
        assert sample["nodes"]["east"] == {"allowed": 16, "denied": 2}
        assert "test-only-secret" not in json.dumps(sample)
        empty = monitor.Monitor(runtime, reporting, "other", "other").sample()
        assert not any(empty["runtime"].values())
        assert empty["nodes"] == {}
        denied = monitor.Monitor(
            replace(runtime, user="sender"), reporting, TENANT, WORKSPACE
        ).sample()
        assert denied["runtime"] is None and denied["nodes"]
        assert _status(denied, "runtime")["retries"] == 0


def test_invalid_source_and_shutdown(healthy: Mock) -> None:
    bad = Mock(return_value=_usage(errors=2**53))
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE, bad)
    response = m.sample()
    assert response["runtime"] and response["observe"] is None
    assert bad.call_count == 1
    m.close()
    with pytest.raises(ValueError, match="closed"):
        m.sample()


def test_retry_budget_and_backoff(
    healthy: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 100.0
    monkeypatch.setattr(monitor, "monotonic", lambda: now)
    monkeypatch.setattr(monitor, "sleep", lambda seconds: None)
    healthy.side_effect = TimeoutError("private")
    m = monitor.Monitor(_DB, _DB, TENANT, WORKSPACE)
    for index, seconds in enumerate([5, 10, 20, 40, 60, 60], 1):
        sample = m.sample()
        assert healthy.call_count == index * 2
        assert _status(sample, "runtime")["retries"] == 1
        now += seconds - 1
        assert _status(m.sample(), "runtime")["latency_ms"] is None
        now += 1
    assert _alerts(sample)["runtime.unavailable"] == "critical"
    healthy.side_effect = None
    assert _status(m.sample(), "runtime")["status"] == "recovered"
    m.close()
