"""Aggregate evidence must never expose diagnostic payloads or claim promotion."""

import json
from unittest.mock import Mock

import pytest

from tools import enterprise_acceptance as runner


@pytest.mark.parametrize("count", [True, 0, -1, 101, "1", 1.5])
def test_invalid_workload(count: object) -> None:
    with pytest.raises(ValueError):
        runner.qualify(count)


def test_local_exercises() -> None:
    report = runner.qualify(2)
    assert report["passed"] and not report["release_ready"]
    assert report["blockers"]
    assert set(report["checks"]) == {"review", "delivery", "lifecycle", "quality"}
    for result in report["checks"].values():
        assert result["completed"] == 2
        assert result["p95_ns"] >= result["median_ns"] >= 0
        assert result["evidence"]


def test_stop_at_first_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    failure = Mock(side_effect=RuntimeError("never print this payload"))
    monkeypatch.setattr(runner, "_CHECKS", {"broken": failure})
    report = runner.qualify(10)
    assert not report["passed"] and not report["release_ready"]
    assert report["checks"]["broken"]["completed"] == 0
    assert "payload" not in json.dumps(report)
    failure.assert_called_once_with()


def test_drift_stops_and_redacts(monkeypatch: pytest.MonkeyPatch) -> None:
    drift = Mock(side_effect=[{"count": 1}, {"private": "unexpected"}])
    monkeypatch.setattr(runner, "_CHECKS", {"drift": drift})
    report = runner.qualify(3)
    assert report["checks"]["drift"] == {"completed": 1, "status": "failed"}
    assert not report["passed"] and "unexpected" not in json.dumps(report)
    assert drift.call_count == 2
