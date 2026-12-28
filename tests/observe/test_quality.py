# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Paired evaluation checks using synthetic, versioned Observe evidence."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from maple.observe import Event, RateCard, usage
from maple.observe._quality import compare_runs


def run(release: str, *scores: int) -> dict[str, Any]:
    samples = {}
    for index, score in enumerate(scores):
        trace = f"{release}.{index}"
        model = Event(
            "private", "svc", trace, trace, 0, "model", "ok", "a", model=release
        )
        grade = replace(model, producer="judge", kind="eval", score_bp=score)
        priced = usage(
            model,
            3,
            2,
            cached_tokens=1,
            reasoning_tokens=1,
            rates=RateCard("r", 2, 4, 1, 8),
        )
        samples[str(index)] = (priced, grade)
    return dict(dataset="private.v1", release=release, samples=samples)


@pytest.fixture
def args() -> dict[str, Any]:
    return dict(
        baseline=run("v1", 9000, 8000),
        candidate=run("v2", 8500, 9500),
        tenant="private",
        dataset="private.v1",
        cases=("1", "0"),
        minimum_bp=8500,
        maximum_drop_bp=500,
        maximum_cost_nusd=34,
    )


@pytest.mark.parametrize(
    "name,value",
    [
        ("tenant", "other"),
        ("dataset", "other"),
        ("dataset", "private text"),
        ("minimum_bp", True),
        ("maximum_drop_bp", 10001),
        ("minimum_bp", -1),
        ("maximum_cost_nusd", 34.0),
        ("maximum_cost_nusd", 2**63),
        ("cases", []),
        ("cases", ()),
        ("cases", ("0", "0")),
        ("cases", ("1",)),
        ("cases", ("0", "2")),
        ("cases", ("0", [])),
        ("cases", ("0",) * 10001),
        ("baseline", None),
    ],
)
def test_invalid_policy_or_coverage(
    args: dict[str, Any], name: str, value: object
) -> None:
    args[name] = value
    with pytest.raises(ValueError):
        compare_runs(**args)


@pytest.mark.parametrize(
    "bad",
    [
        dict(release="v1"),
        dict(release="private text"),
        dict(dataset="other"),
        dict(content="private"),
        dict(samples=[]),
        dict(samples={}),
    ],
)
def test_invalid_run(args: dict[str, Any], bad: dict[str, Any]) -> None:
    args["candidate"].update(bad)
    with pytest.raises(ValueError) as exc:
        compare_runs(**args)
    assert "private" not in str(exc.value)


def test_invalid_pair(args: dict[str, Any]) -> None:
    samples = args["candidate"]["samples"]
    model, grade = samples["0"]
    other, _ = args["baseline"]["samples"]["1"]
    for pair in (
        [model, grade],
        (grade,),
        (grade, model),
        (model, grade.to_dict()),
        (replace(model, tenant="other"), grade),
        (model, replace(grade, tenant="other")),
        (model, replace(grade, score_bp=None)),
        (model, replace(grade, model="")),
        (model, replace(grade, agent="other")),
        (model, replace(grade, kind="bot")),
        (model, replace(grade, trace_id="other")),
        (replace(model, agent="other"), replace(grade, agent="other")),
        (
            replace(model, trace_id=other.trace_id),
            replace(grade, trace_id=other.trace_id),
        ),
        (replace(model, event_id=other.event_id), grade),
        (model, replace(grade, producer=model.producer)),
        (
            replace(
                model,
                prompt_tokens=None,
                completion_tokens=None,
                cached_tokens=0,
                reasoning_tokens=0,
            ),
            grade,
        ),
        (
            replace(
                model,
                rate_id="",
                input_rate=0,
                output_rate=0,
                cached_rate=0,
                reasoning_rate=0,
            ),
            grade,
        ),
    ):
        samples["0"] = pair
        with pytest.raises(ValueError) as exc:
            compare_runs(**args)
        assert "private" not in str(exc.value)


def test_corrupt_evidence_is_revalidated(args: dict[str, Any]) -> None:
    _, grade = args["baseline"]["samples"]["0"]
    object.__setattr__(grade, "score_bp", True)
    with pytest.raises(ValueError):
        compare_runs(**args)


def test_exact_limits_and_aggregate_only(args: dict[str, Any]) -> None:
    assert compare_runs(**args) == dict(
        passed=True,
        cases=2,
        failed_cases=0,
        baseline_cost_nusd=34,
        candidate_cost_nusd=34,
        minimum_candidate_bp=8500,
        worst_drop_bp=500,
        over_budget=False,
    )


@pytest.mark.parametrize(
    "name,limit",
    [("minimum_bp", 8501), ("maximum_drop_bp", 499), ("maximum_cost_nusd", 33)],
)
def test_better_average_cannot_hide_failure(
    args: dict[str, Any], name: str, limit: int
) -> None:
    args[name] = limit
    report = compare_runs(**args)
    assert report["passed"] is False
    assert report["over_budget"] is (name == "maximum_cost_nusd")
    assert report["failed_cases"] == (0 if report["over_budget"] else 1)


@pytest.mark.parametrize("side", ["baseline", "candidate"])
@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("status", ["error", "miss", "denied", "cancelled"])
def test_failed_evidence_blocks(
    args: dict[str, Any], side: str, index: int, status: str
) -> None:
    samples = args[side]["samples"]
    events = list(samples["1"])
    events[index] = replace(events[index], status=status)
    samples["1"] = tuple(events)
    report = compare_runs(**args)
    assert report["passed"] is False
    assert report["failed_cases"] == 1


def test_cost_above_float_precision(args: dict[str, Any]) -> None:
    samples = args["candidate"]["samples"]
    model, grade = samples["0"]
    samples["0"] = (
        usage(model, 1, 0, rates=RateCard("large", 2**53 + 1, 0, 0, 0)),
        grade,
    )
    args["maximum_cost_nusd"] = 2**53 + 17
    report = compare_runs(**args)
    assert report["candidate_cost_nusd"] == 2**53 + 18
    assert report["over_budget"] is True


def test_improvement_with_zero_cost_and_zero_baseline() -> None:
    candidate = run("v2", 10000)
    model, grade = candidate["samples"]["0"]
    candidate["samples"]["0"] = (usage(model, 0, 0), grade)
    result = compare_runs(
        run("v1", 0),
        candidate,
        tenant="private",
        dataset="private.v1",
        cases=("0",),
        minimum_bp=10000,
        maximum_drop_bp=0,
        maximum_cost_nusd=0,
    )
    assert result["passed"] is True
    assert result["worst_drop_bp"] == result["candidate_cost_nusd"] == 0
    assert result["baseline_cost_nusd"] == 17


def test_incomplete_event_rejected(args: dict[str, Any]) -> None:
    model, _ = args["candidate"]["samples"]["1"]
    object.__delattr__(model, "event_id")
    with pytest.raises(ValueError):
        compare_runs(**args)
