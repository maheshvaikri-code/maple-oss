"""Observe reports and gates on synthetic ledger windows."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from maple.observe.analytics import alerts, prometheus, summarize
from maple.observe.contract import Event

CALL = Event(
    "tenantA",
    "nodeA",
    "evtA",
    "traceA",
    1,
    "model",
    "ok",
    "agentA",
    duration_ms=10,
    workflow="flowA",
    model="modelA",
    score_bp=9000,
    prompt_tokens=8,
    completion_tokens=5,
    cached_tokens=3,
    reasoning_tokens=1,
    rate_id="rateA",
    input_rate=10,
    output_rate=20,
    cached_rate=2,
    reasoning_rate=4,
)
UNPRICED = Event(
    "tenantA",
    "nodeB",
    "evtB",
    "traceA",
    2,
    "model",
    "error",
    "agentB",
    model="modelB",
    workflow="flowA",
    retries=2,
)
TOOL = Event(
    "tenantA",
    "nodeA",
    "evtC",
    "traceA",
    3,
    "tool",
    "denied",
    "agentA",
    duration_ms=20,
    workflow="flowA",
    tool="toolA",
    score_bp=0,
)


def test_empty_window_fails_all_requested_gates() -> None:
    report = summarize([])
    assert report["count"] == 0
    assert report["by_agent"] == {}
    assert alerts(report) == []
    assert alerts(
        report,
        min_quality_bp=0,
        max_error_bp=10000,
        max_p95_ms=10,
        max_cost_nusd=0,
        max_quality_drop_bp=0,
    ) == [
        "quality_missing",
        "error_missing",
        "latency_missing",
        "cost_missing",
        "baseline_missing",
    ]


def test_partial_usage_fails_budget_even_below_limit() -> None:
    report = summarize([CALL, UNPRICED, TOOL])
    assert report["known_cost_nusd"] == 140
    assert report["unpriced"] == 1
    assert report["usage_known"] == 1
    assert report["timed"] == report["scored"] == report["model_calls"] == 2
    for field in (
        "prompt_tokens",
        "completion_tokens",
        "cached_tokens",
        "reasoning_tokens",
        "cost_nusd",
        "cost_per_success_nusd",
    ):
        assert report[field] is None
    assert alerts(report, max_cost_nusd=999) == ["cost_missing"]
    assert alerts(summarize([TOOL]), max_cost_nusd=999) == ["cost_missing"]


def test_tenant_boundaries_and_invalid_events() -> None:
    other = replace(CALL, tenant="tenantB")
    with pytest.raises(ValueError, match="tenant"):
        summarize([CALL, other])
    with pytest.raises(ValueError, match="tenant"):
        alerts(summarize([CALL]), summarize([other]), max_quality_drop_bp=0)
    invalid: Any = object()
    with pytest.raises(ValueError):
        summarize([invalid])


def test_mixed_kinds_conserve_chargeback_and_status_counts() -> None:
    miss = replace(TOOL, event_id="evtD", status="miss", score_bp=1)
    events = [CALL, TOOL, UNPRICED, miss]
    report = summarize(iter(events))
    assert report == summarize(reversed(events))
    assert report["tenant"] == "tenantA"
    assert report["quality_bp"] == 3000
    assert report["status_counts"] == {
        "ok": 1,
        "error": 1,
        "denied": 1,
        "cancelled": 0,
        "miss": 1,
    }
    assert report["errors"] == 1
    assert report["error_bp"] == 2500
    assert report["retries"] == 2
    assert report["by_tool"]["toolA"] == report["by_kind"]["tool"]
    assert report["by_workflow"]["flowA"]["count"] == 4
    assert report["by_agent"]["agentA"]["cost_nusd"] == 140
    assert report["by_agent"]["agentB"]["cost_nusd"] is None
    assert report["by_model"]["modelA"]["p95_ms"] == 10
    assert report["by_model"]["modelB"]["error_bp"] == 10000
    for field in ("by_agent", "by_kind", "by_workflow", "by_model"):
        assert sum(row["known_cost_nusd"] for row in report[field].values()) == 140


def test_known_usage_without_pricing_retains_token_counts() -> None:
    event = replace(UNPRICED, prompt_tokens=2, completion_tokens=1)
    report = summarize([event, CALL])
    assert report["cost_nusd"] is None
    assert report["prompt_tokens"] == 10
    assert report["completion_tokens"] == 6
    assert report["cached_tokens"] == 3
    assert report["reasoning_tokens"] == 1


def test_nearest_rank_latency_and_cost_of_failed_attempts() -> None:
    report = summarize(
        replace(
            CALL, event_id=str(i), duration_ms=i, status="error" if i == 1 else "ok"
        )
        for i in range(1, 101)
    )
    assert (report["p50_ms"], report["p95_ms"], report["p99_ms"]) == (50, 95, 99)
    assert report["cost_per_success_nusd"] == 142
    assert summarize([replace(CALL, status="error")])["cost_per_success_nusd"] is None


def test_gate_boundaries_and_regressions() -> None:
    baseline = summarize([CALL])
    current = summarize([CALL, TOOL, UNPRICED])
    assert (
        alerts(
            current,
            baseline,
            min_quality_bp=4500,
            max_error_bp=3334,
            max_p95_ms=20,
            max_quality_drop_bp=4500,
        )
        == []
    )
    assert alerts(baseline, max_cost_nusd=140) == []
    assert alerts(baseline, max_cost_nusd=139) == ["budget_exceeded"]
    assert alerts(
        current,
        baseline,
        min_quality_bp=4501,
        max_error_bp=3333,
        max_p95_ms=19,
        max_quality_drop_bp=4499,
    ) == [
        "quality_low",
        "error_high",
        "latency_high",
        "quality_drop",
    ]
    assert alerts(current, summarize([UNPRICED]), max_quality_drop_bp=0) == [
        "baseline_missing"
    ]
    assert alerts(summarize([UNPRICED]), baseline, max_quality_drop_bp=0) == [
        "quality_missing"
    ]


@pytest.mark.parametrize(
    "options",
    [
        {"max_error_bp": 10001},
        {"max_quality_drop_bp": -1},
        {"max_p95_ms": False},
        {"min_quality_bp": 1.5},
        {"max_cost_nusd": -1},
    ],
)
def test_invalid_limits_raise(options: Any) -> None:
    with pytest.raises(ValueError):
        alerts(summarize([CALL]), **options)


def test_prometheus_fixed_series_and_no_identifiers() -> None:
    report = summarize([CALL, UNPRICED, TOOL])
    report["unsafe\ninjected"] = 42
    report["p50_ms"] = "50\ninjected"
    output = prometheus(report)
    assert "maple_observe_count 3\n" in output
    assert "maple_observe_cost_nusd NaN\n" in output
    assert "injected" not in output
    assert "tenantA" not in output
    assert "{" not in output
    assert [line.split()[0] for line in output.splitlines()] == [
        line.split()[0] for line in prometheus(summarize([])).splitlines()
    ]


def test_no_rounding_at_budget_boundary_or_confusing_free_with_unknown() -> None:
    free = replace(CALL, input_rate=0, output_rate=0, cached_rate=0, reasoning_rate=0)
    assert alerts(summarize([free]), max_cost_nusd=0) == []
    rate = 2**62 + 1
    report = summarize([replace(free, input_rate=rate)])
    assert report["cost_nusd"] == 5 * rate
    assert alerts(report, max_cost_nusd=5 * rate - 1) == ["budget_exceeded"]


def test_model_benchmark_excludes_other_events_with_model_metadata() -> None:
    report = summarize([CALL, replace(TOOL, model=CALL.model)])
    assert report["by_model"]["modelA"]["count"] == 1
    assert report["by_model"]["modelA"]["quality_bp"] == 9000
    assert report["quality_bp"] == 4500


def test_oversized_generator_stops_at_first_excess_event() -> None:
    from itertools import repeat

    events = repeat(CALL, 100002)
    with pytest.raises(ValueError, match="100000"):
        summarize(events)
    assert list(events) == [CALL]


def test_producer_limit_applies_separately_per_dimension() -> None:
    events = [replace(CALL, producer=str(i), agent=str(i)) for i in range(1000)]
    report = summarize(events)
    assert len(report["by_producer"]) == len(report["by_agent"]) == 1000
    assert report["by_producer"]["42"]["cost_nusd"] == 140
    with pytest.raises(ValueError, match="1000 groups"):
        summarize(events + [CALL])
