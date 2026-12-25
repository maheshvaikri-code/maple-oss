"""Observe metadata and pricing invariants."""

from __future__ import annotations

import json
from dataclasses import FrozenInstanceError, replace
from typing import Any

import pytest

from maple.observe.contract import Event, RateCard, usage

MODEL = Event("org", "svc", "e", "trace", 0, "model", "ok", "a", model="m")
CARD = RateCard("v1", 5, 8, 1, 9)


@pytest.mark.parametrize(
    "field", ["input_rate", "output_rate", "cached_rate", "reasoning_rate"]
)
def test_incomplete_wire_pricing_rejected(field: str) -> None:
    data = usage(MODEL, 1, 1, rates=CARD).to_dict()
    del data[field]
    with pytest.raises(ValueError):
        Event.from_dict(data)


@pytest.mark.parametrize("field", ["version", "agent", "timestamp_ms"])
def test_missing_required_field_rejected(field: str) -> None:
    data = MODEL.to_dict()
    del data[field]
    with pytest.raises(ValueError):
        Event.from_dict(data)


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "unknown"},
        {"status": []},
        {"status": "bad"},
        {"tenant": ""},
        {"producer": ".abc"},
        {"workflow": None},
        {"trace_id": "a" * 97},
        {"event_id": "a\n"},
        {"parent_id": "é"},
        {"tool": "secret value"},
        {"version": 2},
        {"version": True},
        {"timestamp_ms": 253402300800000},
        {"timestamp_ms": -1},
        {"duration_ms": 1.0},
        {"score_bp": 10001},
        {"retries": 2**63},
        {"model": ""},
        {"prompt_tokens": 0},
        {"completion_tokens": 0},
        {"cached_tokens": 1},
        {"reasoning_tokens": 1},
        {"prompt_tokens": False, "completion_tokens": 0},
        {"kind": "agent", "prompt_tokens": 0, "completion_tokens": 0},
        {"kind": "agent", "rate_id": "v1"},
        {"input_rate": 1},
        {"output_rate": False},
        {"rate_id": "v1", "cached_rate": -1},
    ],
)
def test_invalid_metadata_rejected(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError) as exc:
        Event.from_dict(dict(MODEL.to_dict(), **changes))
    assert "secret" not in str(exc.value)


def test_wire_is_closed_and_detached() -> None:
    data = MODEL.to_dict()
    assert len(data) == 25
    assert data.pop("duration_ms") is None
    assert Event.from_dict(data) == MODEL
    data["secret"] = "private"
    with pytest.raises(ValueError) as exc:
        Event.from_dict(data)
    assert "secret" not in str(exc.value)
    assert "private" not in str(exc.value)
    with pytest.raises(FrozenInstanceError):
        setattr(MODEL, "agent", "other")


def test_unknown_distinct_from_zero() -> None:
    assert replace(MODEL, kind="agent").cost_nusd is None
    assert replace(MODEL, rate_id="v1").cost_nusd is None
    assert usage(MODEL, 0, 0).cost_nusd is None
    assert usage(MODEL, 0, 0, rates=CARD).cost_nusd == 0
    assert usage(MODEL, 2, 4, rates=RateCard("free", 0, 0, 0, 0)).cost_nusd == 0


def test_price_subsets_once_and_roundtrip() -> None:
    model = replace(MODEL, timestamp_ms=253402300799999, agent="a" * 96, score_bp=10000)
    for cached in range(4):
        for reasoning in range(3):
            event = usage(
                model,
                3,
                2,
                cached_tokens=cached,
                reasoning_tokens=reasoning,
                rates=CARD,
            )
            assert event.cost_nusd == 31 - 4 * cached + reasoning
            assert Event.from_dict(json.loads(json.dumps(event.to_dict()))) == event
            assert usage(event, 3, 2).cost_nusd == 31
    assert model.prompt_tokens is None


def test_invalid_usage_and_pricing_rejected() -> None:
    with pytest.raises(ValueError):
        usage(MODEL, 1, 2, cached_tokens=2)
    with pytest.raises(ValueError):
        usage(MODEL, 1, 2, reasoning_tokens=3)
    with pytest.raises(ValueError):
        RateCard("", 1, 2, 3, 4)
    with pytest.raises(ValueError):
        RateCard("v1", 1, 2, False, 4)
