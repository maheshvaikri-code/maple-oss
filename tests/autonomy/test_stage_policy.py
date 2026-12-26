"""Executable specification of the private stage evaluator."""

import json
import time
from typing import Any
from unittest.mock import patch

import pytest

from maple.autonomy._stage_policy import StagePolicy

REVIEW = dict(
    id="review",
    stage="tool.before",
    target="payment.execute",
    effect="require_approval",
    when=dict(key="amount", op="gte", value=10000),
)
BLOCK = dict(
    id="blocked",
    stage="tool.before",
    effect="deny",
    when=dict(key="blocked", op="eq", value=True),
)
BASE = dict(
    schema=1,
    tenant="company",
    revision="v1",
    stages=["tool.before"],
    rules=[REVIEW, BLOCK],
)


def policy(**kwargs: Any) -> StagePolicy:
    return StagePolicy(json.dumps({**BASE, **kwargs}))


def evaluate(p: StagePolicy, **kwargs: Any) -> Any:
    context: Any = dict(
        tenant="company",
        revision="v1",
        stage="tool.before",
        target="payment.execute",
        facts={"amount": 10000, "blocked": False},
        deadline=time.monotonic() + 10,
    )
    context.update(kwargs)
    return p.evaluate(**context)


def test_roundtrip_and_scope() -> None:
    p = policy()
    assert StagePolicy(p.to_json()) == p
    assert evaluate(p).effect == "require_approval"
    assert evaluate(p, facts={"amount": 9999, "blocked": False}).effect == "allow"
    assert (
        evaluate(p, target="payment.lookup", facts={"blocked": False}).effect == "allow"
    )
    assert (
        evaluate(p, target="payment.lookup", facts={"blocked": True}).effect == "deny"
    )
    with pytest.raises(TypeError):
        bool(evaluate(p))


def test_edge_guard_and_proposed_state() -> None:
    rule = dict(
        REVIEW,
        stage="edge.traverse",
        target="check.pay",
        when=dict(key="visit", op="gt", value=1),
    )
    p = policy(stages=["edge.traverse"], rules=[rule])
    for visit, effect in [(1, "allow"), (2, "require_approval")]:
        assert (
            evaluate(
                p, stage="edge.traverse", target="check.pay", facts={"visit": visit}
            ).effect
            == effect
        )
    assert evaluate(p).effect == "deny"


def test_deny_dominates_and_all_reviews_are_kept() -> None:
    second = dict(REVIEW, id="second")
    for rules in [[REVIEW, second, BLOCK], [BLOCK, REVIEW, second]]:
        p = policy(rules=rules)
        assert evaluate(p).rules == ("review", "second")
        result = evaluate(p, facts={"amount": 10001, "blocked": True})
        assert result.effect == "deny" and result.rules == ("blocked",)


@pytest.mark.parametrize(
    "changes",
    [
        {"tenant": "other"},
        {"revision": "stale"},
        {"target": ""},
        {"stage": "model.before"},
        {"facts": {}},
        {"facts": {"amount": True, "blocked": False}},
        {"facts": {"amount": 0, "blocked": 0}},
        {"facts": {"amount": 2**53, "blocked": False}},
        {"facts": {"amount": 1.5, "blocked": False}},
        {"facts": {"amount": 0}},
        {"facts": {str(i): 0 for i in range(129)}},
        {"deadline": float("nan")},
        {"deadline": float("inf")},
    ],
)
def test_refuse_invalid_context(changes: Any) -> None:
    assert evaluate(policy(), **changes).effect == "deny"


@pytest.mark.parametrize("times", [[10], [7, 10], [7, 6], [7, float("nan")]])
def test_deadline_and_rollback(times: Any) -> None:
    with patch("maple.autonomy._stage_policy.monotonic", side_effect=times):
        assert evaluate(policy(), deadline=10).effect == "deny"


@pytest.mark.parametrize(
    "changes",
    [
        dict(schema=True),
        dict(schema=2),
        dict(stages=["unknown"]),
        dict(stages=["tool.before"] * 2),
        dict(stages=["tool.before", "node.enter"]),
        dict(rules=[]),
        dict(rules=[BLOCK, BLOCK]),
        dict(rules=[dict(BLOCK, id=str(i)) for i in range(129)]),
        dict(rules=[dict(REVIEW, target=None)]),
        dict(rules=[dict(REVIEW, effect="allow")]),
        dict(rules=[dict(REVIEW, extra=1)]),
        dict(rules=[dict(REVIEW, when=dict(key="flag", op="gt", value=True))]),
        dict(rules=[dict(REVIEW, when=dict(key="a", op="eval", value="x"))]),
        dict(rules=[dict(REVIEW, when=dict(key="a", op="eq", value=None))]),
        dict(tenant="x" * 129),
        dict(revision=""),
        dict(unexpected="secret"),
    ],
)
def test_reject_bad_policy(changes: Any) -> None:
    with pytest.raises(ValueError, match="^invalid stage policy$"):
        policy(**changes)


def test_redaction_and_unique_json() -> None:
    p = policy(
        rules=[dict(BLOCK, when=dict(key="private", op="eq", value="private-value"))]
    )
    decision = evaluate(p, facts={"private": "private-value"})
    assert decision.effect == "deny"
    assert "private-value" not in repr((p, decision, p.rules))
    for raw in (
        p.to_json().replace('"eq"', '"gt","op":"eq"'),
        "[" * 5000,
        "x" * 65537,
        '{"key":"private-value","key":2}',
        '["[[[[["]',
    ):
        with pytest.raises(ValueError) as error:
            StagePolicy(raw)
        assert error.value.__context__ is None
        assert "private-value" not in str(error.value)


def test_nested_document_rejected_before_decode() -> None:
    with patch("maple.autonomy._stage_policy.json.loads") as decode:
        with pytest.raises(ValueError):
            StagePolicy('{"x":' + "[" * 10 + "]" * 10 + "}")
        decode.assert_not_called()


def test_boolean_and_integer_policies_are_distinct() -> None:
    boolean = policy(rules=[BLOCK])
    integer = policy(rules=[dict(BLOCK, when=dict(key="blocked", op="eq", value=1))])
    assert boolean != integer
    assert len({boolean, integer}) == 2
    assert StagePolicy(boolean.to_json()).to_json() == boolean.to_json()
