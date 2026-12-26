"""Offline failure controls for rolling qualification."""

from __future__ import annotations

import subprocess
from unittest.mock import Mock

import pytest

from maple.durable import DurableClient, Registry
from tools import durable_rolling_drill as rolling


def _client() -> Mock:
    client = Mock(spec=DurableClient)
    client.submit.return_value = {"run_id": "id"}
    client.status.return_value = {"state": "succeeded"}
    client.result.return_value = {"echo": "probe"}
    client.history.return_value = [
        {"kind": kind, "agent_id": "old-1", "generation": 1}
        for kind in ["accepted", "queued", "claimed", "completed", "succeeded"]
    ]
    return client


@pytest.mark.parametrize("fault", ["retry", "wrong-worker", "result", "receipt"])
def test_rolling_refuses_false_success(fault: str) -> None:
    client = _client()
    if fault == "retry":
        client.history.return_value.insert(2, {"kind": "claimed"})
    elif fault == "wrong-worker":
        client.history.return_value[2]["agent_id"] = "other-1"
    elif fault == "result":
        client.result.return_value = {"echo": "different"}
    else:
        client.submit.return_value = {"run_id": "changed"}
    with pytest.raises(RuntimeError):
        rolling._verify(client, "probe", {"run_id": "id"}, {"old-1"})


def test_rolling_refuses_lost_incumbent_during_startup() -> None:
    registry = Mock(spec=Registry)
    registry.discover.return_value = [{"agent_id": "new-1"}]
    with pytest.raises(RuntimeError, match="registration"):
        rolling._ready(registry, {"old-1", "new-1"}, "new-1")


def test_rolling_reaps_stuck_child() -> None:
    child = Mock(spec=subprocess.Popen)
    child.stdin = Mock()
    child.poll.return_value = None
    child.wait.side_effect = [subprocess.TimeoutExpired("worker", 10), -9]
    with pytest.raises(subprocess.TimeoutExpired):
        rolling._drain(child)
    child.kill.assert_called_once()
    assert child.wait.call_count == 2


def test_rolling_child_refuses_caller_directory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rolling.sys, "argv", ["-c", "candidate"])
    with pytest.raises(RuntimeError, match="private rolling lab"):
        rolling._serve()


def test_rolling_accepts_single_claim_and_identical_receipt() -> None:
    client = _client()
    rolling._verify(client, "probe", {"run_id": "id"}, {"old-1", "new-1"})
    client.submit.assert_called_once_with("probe", "echo", "1", "probe", rolling._PLAN)


def test_rolling_startup_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rolling, "_TIMEOUT", 0)
    registry = Mock(spec=Registry)
    registry.discover.return_value = [{"agent_id": "old-1"}]
    with pytest.raises(TimeoutError):
        rolling._ready(registry, {"old-1", "new-1"}, "new-1")
