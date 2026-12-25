# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Serialized worker interleavings with deterministic database timestamps."""

import json
from typing import Any
from uuid import UUID

import pytest

from maple.connect.contract import ConnectError
from maple.connect.resilience import Limits
from maple.connect.shared_guard import (
    acquire,
    finish,
    new_state,
    snapshot,
    valid,
    validate,
)


def test_expiry_at_deadline_releases_capacity_and_counts_once() -> None:
    state = new_state()
    limits = Limits(concurrency=1, failures=2)
    first = acquire(state, limits, 0, 3)
    assert valid(state, first, 2.99)
    assert not finish(state, first, "success", 3)
    assert not valid(state, first, 3)
    second = acquire(state, limits, 3, 2)
    assert valid(state, second, 3)
    assert acquire(state, limits, 5, 2) == "circuit_open"
    health = snapshot(state, limits, 5)
    assert health["failures"] == health["expired"] == 2
    assert health["successes"] == health["in_flight"] == 0
    assert health["state"] == "open"


def test_crashed_probe_reopens_and_late_workers_cannot_close() -> None:
    state = new_state()
    limits = Limits(failures=1, cooldown=5)
    old_success = acquire(state, limits, 0, 20)
    old_failure = acquire(state, limits, 0, 20)
    assert finish(state, acquire(state, limits, 0, 1), "failed", 0)
    assert acquire(state, limits, 4, 1) == "circuit_open"
    assert snapshot(state, limits, 5)["state"] == "half_open"
    probe = acquire(state, limits, 5, 2)
    state = json.loads(json.dumps(state, allow_nan=False, sort_keys=True))
    assert finish(state, old_success, "success", 6)
    assert acquire(state, limits, 6, 1) == "circuit_open"
    assert not valid(state, probe, 7)
    assert snapshot(state, limits, 7)["retry_after"] == 5
    assert acquire(state, limits, 11, 1) == "circuit_open"
    assert finish(state, acquire(state, limits, 12, 1), "cancelled", 12)
    next_probe = acquire(state, limits, 12, 1)
    assert not finish(state, probe, "success", 12)
    assert acquire(state, limits, 12, 1) == "circuit_open"
    assert finish(state, next_probe, "success", 12)
    assert finish(state, old_failure, "failed", 13)
    assert not finish(state, old_failure, "failed", 13)
    assert snapshot(state, limits, 13) == dict(
        condition="healthy",
        state="closed",
        consecutive_failures=0,
        successes=2,
        failures=3,
        in_flight=0,
        expired=1,
        retry_after=0,
        busy=0,
        circuit_open=4,
        rate_limited=0,
    )


def test_sliding_window_and_rejections_across_json_roundtrip() -> None:
    state = new_state()
    limits = Limits(calls=2, concurrency=1, window=10)
    first = acquire(state, limits, 0, 10)
    assert UUID(first).version == 4
    assert acquire(state, limits, 1, 2) == "busy"
    assert finish(state, first, "success", 2)
    assert finish(state, acquire(state, limits, 3, 1), "cancelled", 3)
    state = json.loads(json.dumps(state, allow_nan=False))
    assert acquire(state, limits, 9, 2) == "rate_limited"
    health = snapshot(state, limits, 9)
    assert health["busy"] == health["rate_limited"] == health["retry_after"] == 1
    assert valid(state, acquire(state, limits, 10, 1), 10)
    assert snapshot(state, limits, 10)["retry_after"] == 3


@pytest.mark.parametrize("bad", [True, float("nan"), float("inf"), 9, 10**500])
def test_clock_fault_does_not_mutate_state(bad: Any) -> None:
    state = new_state()
    ticket = acquire(state, Limits(), 10, 1)
    before = json.dumps(state)
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        finish(state, ticket, "success", bad)
    assert json.dumps(state) == before


@pytest.mark.parametrize("lease", [0, -1, True, float("inf"), float("nan")])
def test_bad_lease_does_not_consume_quota(lease: Any) -> None:
    state = new_state()
    with pytest.raises(ConnectError, match="^invalid$"):
        acquire(state, Limits(), 0, lease)
    assert state == new_state()


def test_limits_and_settlement_validation() -> None:
    state = new_state()
    for limits in [Limits(calls=4097), Limits(concurrency=257)]:
        with pytest.raises(ConnectError, match="^invalid$"):
            acquire(state, limits, 0, 2)
    limits = Limits(calls=4096, concurrency=256)
    tickets = {acquire(state, limits, 0, 2) for _ in range(256)}
    assert len(tickets) == 256
    with pytest.raises(ConnectError, match="^invalid$"):
        finish(state, tickets.pop(), "other", 0)
    assert acquire(state, limits, 0, 2) == "busy"
    assert len(json.dumps(state)) < 1024 * 1024


@pytest.mark.parametrize(
    "patch",
    [
        {"active": {"unexpected": [12, 0]}},
        {"probe": "unknown"},
        {"opened": 0},
        {"policy": {"calls": 1}},
        {"expired": True},
        {"generation": -1},
        {"starts": [3, 2]},
        {"last": None},
        {"calls": 5},
    ],
)
def test_corrupt_state_fails_closed_without_mutation(patch: Any) -> None:
    state = new_state()
    limits = Limits()
    acquire(state, limits, 4, 10)
    state.update(patch)
    before = json.dumps(state)
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        snapshot(state, limits, 5)
    assert json.dumps(state) == before


def test_policy_binding_and_full_rate_window() -> None:
    state = new_state()
    limits = Limits(calls=4096)
    snapshot(state, limits, 0)
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        validate(state, Limits())
    state["starts"] = [0] * limits.calls
    assert acquire(state, limits, 59, 2) == "rate_limited"
    assert valid(state, acquire(state, limits, 60, 2), 60)
    assert snapshot(state, limits, 60)["retry_after"] == 0
