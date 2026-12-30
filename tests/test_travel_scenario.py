"""Offline branching, historical evidence and simulated Observe usage."""

from __future__ import annotations

from copy import deepcopy
from itertools import product
from typing import Any
from unittest.mock import patch

import pytest

from maple.timetravel import _scenario
from maple.timetravel._compare import compare
from maple.timetravel._scenario import DEFAULTS, STAGES, fork, step, validate


def original() -> list[dict[str, Any]]:
    frames = []
    state: dict[str, Any] = {}
    for stage in STAGES:
        state = step(stage, state, DEFAULTS)
        frames.append({"stage": stage, "state": state})
    return frames


@pytest.mark.parametrize(
    "index,changes",
    [
        (False, {"days": 3}),
        (1.0, {"days": 4}),
        (-1, {"model": "detailed"}),
        (3, {"days": 4}),
        (2, {"agent": "speed"}),
        (2, {"days": 3}),
        (1, {}),
        (0, {"days": 7}),
        (0, {"days": True}),
        (0, {"days": 1.0}),
        (1, {"budget": 99}),
        (1, {"budget": 10001}),
        (1, {"days": 0}),
        (1, {"days": 31}),
        (1, {"agent": []}),
        (1, {"model": "live"}),
        (0, {"review": "recorded"}),
        (0, {"agent": "speed", "tool": "buy"}),
    ],
)
def test_reject_before_work(index: Any, changes: dict[str, Any]) -> None:
    source = original()
    with patch.object(_scenario, "step") as handler, pytest.raises(ValueError):
        fork(source, DEFAULTS, index, changes)
    handler.assert_not_called()
    assert source == original()


@pytest.mark.parametrize(
    "field,value",
    [
        ("promptTokens", 60.0),
        ("completionTokens", True),
        ("draft", "approved"),
        ("review", "recorded"),
        ("model", []),
        ("days", 8),
        ("selected", None),
    ],
)
def test_reject_inconsistent_draft(field: str, value: Any) -> None:
    frames = original()
    frames[-1]["state"][field] = value
    with pytest.raises(ValueError):
        validate(frames, DEFAULTS)


def test_reject_malformed_evidence() -> None:
    source = original()
    with pytest.raises(ValueError):
        step("request", {"approved": True}, DEFAULTS)
    with pytest.raises(ValueError):
        validate(source[:-1], DEFAULTS)
    with pytest.raises(ValueError):
        validate(source, dict(DEFAULTS, budget=1200.0))
    source[1]["state"]["offers"][2]["days"] = True
    with pytest.raises(ValueError):
        fork(source, DEFAULTS, 1, {"days": 1})


def test_nested_forks_apply_only_after_checkpoint() -> None:
    source = original()
    changes = {"budget": 10000, "days": 30, "agent": "speed", "model": "detailed"}
    child, settings = fork(source, DEFAULTS, 1, changes)
    assert source == original()
    assert child[:2] == source[:2]
    assert child[2]["state"]["selected"]["supplier"] == "Cedar"
    assert settings == changes
    with patch.object(_scenario, "step", wraps=step) as handler:
        validate(child, settings)
        handler.assert_not_called()
        grandchild, effective = fork(child, settings, 1, {"model": "brief"})
        assert [call.args[0] for call in handler.call_args_list] == [
            "selection",
            "draft",
        ]
    assert grandchild[:2] == source[:2]
    assert effective == dict(DEFAULTS, agent="speed")
    assert grandchild[-1]["state"]["selected"]["supplier"] == "Birch"
    grandchild[1]["state"]["offers"].clear()
    assert child[:2] == source[:2]
    with pytest.raises(ValueError):
        fork(child, settings, 1, {"budget": 1200})


def test_nested_retain_input_from_offers() -> None:
    child, settings = fork(original(), DEFAULTS, 0, {"days": 1})
    assert child[1]["state"]["days"] == 1
    assert child[2]["state"]["selected"] is None
    nested, effective = fork(child, settings, 1, {"budget": 1500})
    assert nested[2]["state"]["selected"]["supplier"] == "Cedar"
    assert effective["days"] == 1
    draft, final = fork(nested, effective, 2, {"model": "detailed"})
    assert draft[:3] == nested[:3]
    assert final == dict(effective, model="detailed")


def test_comparison_reuse_and_rates() -> None:
    frames = original()
    child, settings = fork(frames, DEFAULTS, 0, {"agent": "speed", "model": "detailed"})
    left = {"frames": frames, "settings": DEFAULTS, "id": "source"}
    right = {
        "frames": child,
        "settings": settings,
        "id": "branch",
        "parent": "source",
        "fork": 0,
    }
    with patch.object(_scenario, "step") as handler:
        same = compare("red", left, deepcopy(left))
        report = compare("red", left, right)
    handler.assert_not_called()
    assert same["reusedStages"] == 4
    assert (
        same["baseline"]
        == same["candidate"]
        == report["baseline"]
        == {
            "supplier": "Alder",
            "price": 900,
            "days": 6,
            "eligible": True,
            "tokens": 80,
            "costNusd": 100000,
            "newTokens": 0,
            "newCostNusd": 0,
        }
    )
    assert report["reusedStages"] == 1
    assert report["candidate"] == {
        "supplier": "Birch",
        "price": 1100,
        "days": 3,
        "eligible": True,
        "tokens": 120,
        "costNusd": 180000,
        "newTokens": 120,
        "newCostNusd": 180000,
    }
    assert report["delta"] == {
        "price": 200,
        "days": -3,
        "tokens": 40,
        "costNusd": 80000,
    }
    with pytest.raises(ValueError):
        compare("red", right, left)


def test_no_match_has_no_price_delta() -> None:
    frames = original()
    child, settings = fork(frames, DEFAULTS, 1, {"budget": 100})
    left = {"frames": frames, "settings": DEFAULTS, "id": "source"}
    right = {
        "frames": child,
        "settings": settings,
        "id": "branch",
        "parent": "source",
        "fork": 1,
    }
    report = compare("blue", left, right)
    assert report["candidate"]["eligible"] is False
    assert report["candidate"]["supplier"] is None
    assert report["delta"] == {"price": None, "days": None, "tokens": 0, "costNusd": 0}
    assert report["candidate"]["newTokens"] == 80


@pytest.mark.parametrize(
    "agent,choice,text",
    [
        ("value", 1, "Consider Birch."),
        ("speed", 0, "Consider Alder."),
        ("value", None, "No eligible offer."),
        ("speed", None, "No eligible offer."),
    ],
)
def test_reject_inconsistent_decision_without_executing(
    agent: str, choice: int | None, text: str
) -> None:
    frames = original()
    settings = dict(DEFAULTS, agent=agent)
    for frame in frames[2:]:
        state = frame["state"]
        state["agent"] = agent
        state["selected"] = state["offers"][choice] if choice is not None else None
    frames[-1]["state"]["draft"] = text
    with patch.object(_scenario, "step") as handler, pytest.raises(ValueError):
        validate(frames, settings)
    handler.assert_not_called()


def test_selection_at_supplier_price_and_delivery_boundaries() -> None:
    frames = original()
    # Listed in ascending price and descending delivery time. The first
    # eligible supplier is cheapest, the last is fastest.
    offers = [(900, 6, "Alder"), (1100, 3, "Birch"), (1500, 1, "Cedar")]
    for budget, days, agent, model in product(
        (100, 899, 900, 1099, 1100, 1499, 1500, 10000),
        (1, 2, 3, 5, 6, 7, 30),
        ("speed", "value"),
        ("brief", "detailed"),
    ):
        settings = dict(budget=budget, days=days, agent=agent, model=model)
        eligible = [
            name for price, delay, name in offers if price <= budget and delay <= days
        ]
        expected = eligible[0 if agent == "value" else -1] if eligible else None
        for index in (0, 1):
            candidate, actual = fork(frames, DEFAULTS, index, settings)
            assert actual == settings
            assert candidate[: index + 1] == frames[: index + 1]
            selected = candidate[-1]["state"]["selected"] or {}
            assert selected.get("supplier") == expected
    assert frames == original()
