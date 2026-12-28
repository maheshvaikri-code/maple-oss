# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline release comparisons over authenticated, host-supplied evidence."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, Set, Tuple

from .contract import Event, _identifier, _integer

_MAX_CASES = 10_000
_FULL_SCORE = 10_000


def _samples(
    run: Dict[str, Any], dataset: str, cases: Set[str]
) -> Dict[str, Tuple[Event, Event]]:
    if (
        type(run) is not dict
        or len(run) != 3
        or any(type(key) is not str for key in run)
        or run.keys() != {"dataset", "release", "samples"}
    ):
        raise ValueError("expected dataset, release and samples")
    _identifier(run["dataset"])
    _identifier(run["release"])
    if run["dataset"] != dataset:
        raise ValueError("unexpected evaluation dataset")
    samples = run["samples"]
    if (
        type(samples) is not dict
        or len(samples) != len(cases)
        or any(type(key) is not str for key in samples)
        or samples.keys() != cases
    ):
        raise ValueError("expected exact evaluation case coverage")
    return samples


def _measure(
    pair: Tuple[Event, Event],
    tenant: str,
    identities: Set[Tuple[str, str]],
    traces: Set[str],
) -> Tuple[str, int, int, bool]:
    if (
        type(pair) is not tuple
        or len(pair) != 2
        or any(type(event) is not Event for event in pair)
    ):
        raise ValueError("expected a pair of Observe events")
    # Rebuild to enforce the Observe contract even on corrupted frozen objects.
    try:
        model, grade = (replace(event) for event in pair)
    except AttributeError as exc:
        raise ValueError("incomplete Observe event") from exc
    for event in (model, grade):
        identity = (event.producer, event.event_id)
        if event.tenant != tenant or identity in identities:
            raise ValueError("foreign or repeated evaluation evidence")
        identities.add(identity)
    if (
        model.kind != "model"
        or grade.kind != "eval"
        or model.model != grade.model
        or model.agent != grade.agent
        or model.trace_id != grade.trace_id
        or model.trace_id in traces
    ):
        raise ValueError("expected matching model and evaluation on a distinct trace")
    traces.add(model.trace_id)
    cost = model.cost_nusd
    if cost is None or grade.score_bp is None:
        raise ValueError("expected priced usage and a score")
    return model.agent, cost, grade.score_bp, model.status == grade.status == "ok"


def compare_runs(
    baseline: Dict[str, Any],
    candidate: Dict[str, Any],
    *,
    tenant: str,
    dataset: str,
    cases: Tuple[str, ...],
    minimum_bp: int,
    maximum_drop_bp: int,
    maximum_cost_nusd: int,
) -> Dict[str, int]:
    """Return aggregate checks for two complete releases, or raise ValueError.

    The host authenticates each case assignment. Any non-ok status or quality
    violation fails that case once. The cost cap applies to the candidate as a
    whole. Improvements count as zero drop.
    """
    _identifier(tenant)
    _identifier(dataset)
    _integer(minimum_bp, _FULL_SCORE)
    _integer(maximum_drop_bp, _FULL_SCORE)
    _integer(maximum_cost_nusd)
    if type(cases) is not tuple or not 1 <= len(cases) <= _MAX_CASES:
        raise ValueError("expected 1 to 10000 evaluation cases")
    for case in cases:
        _identifier(case)
    expected = set(cases)
    if len(expected) != len(cases):
        raise ValueError("duplicate evaluation case")
    before = _samples(baseline, dataset, expected)
    after = _samples(candidate, dataset, expected)
    if baseline["release"] == candidate["release"]:
        raise ValueError("expected distinct evaluation releases")

    identities: Set[Tuple[str, str]] = set()
    traces: Set[str] = set()
    baseline_cost = candidate_cost = failed = worst_drop = 0
    lowest = _FULL_SCORE
    for case in cases:
        agent, old_cost, old_score, old_ok = _measure(
            before[case], tenant, identities, traces
        )
        new_agent, cost, score, ok = _measure(after[case], tenant, identities, traces)
        if agent != new_agent:
            raise ValueError("case agent changed between releases")
        baseline_cost += old_cost
        candidate_cost += cost
        lowest = min(lowest, score)
        drop = old_score - score
        worst_drop = max(worst_drop, drop)
        if not old_ok or not ok or score < minimum_bp or drop > maximum_drop_bp:
            failed += 1

    over_budget = candidate_cost > maximum_cost_nusd
    return {
        "passed": failed == 0 and not over_budget,
        "cases": len(cases),
        "failed_cases": failed,
        "baseline_cost_nusd": baseline_cost,
        "candidate_cost_nusd": candidate_cost,
        "minimum_candidate_bp": lowest,
        "worst_drop_bp": worst_drop,
        "over_budget": over_budget,
    }
