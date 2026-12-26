# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Deterministic window metrics for a single tenant's deduplicated ledger."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import islice
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .contract import _STATUSES, Event

__all__ = ["summarize", "alerts", "prometheus"]

_MAX_ROWS = 100_000
_MAX_GROUPS = 1_000
_TOKENS = ("prompt_tokens", "completion_tokens", "cached_tokens", "reasoning_tokens")


def _ceil_ratio(total: int, count: int) -> Optional[int]:
    return (total + count - 1) // count if count else None


def _metrics(rows: List[Event]) -> Dict[str, Any]:
    statuses = Counter(row.status for row in rows)
    scores = [row.score_bp for row in rows if row.score_bp is not None]
    times = sorted(row.duration_ms for row in rows if row.duration_ms is not None)
    calls = [row for row in rows if row.kind == "model"]
    usage_known = sum(call.prompt_tokens is not None for call in calls)
    costs = [cost for cost in (call.cost_nusd for call in calls) if cost is not None]
    known = sum(costs)
    complete = bool(costs) and len(costs) == len(calls)
    successes = sum(call.status == "ok" for call in calls)
    result: Dict[str, Any] = {
        "tenant": rows[0].tenant if rows else None,
        "count": len(rows),
        "status_counts": {status: statuses[status] for status in _STATUSES},
        "errors": statuses["error"],
        "error_bp": _ceil_ratio(statuses["error"] * 10000, len(rows)),
        "retries": sum(row.retries for row in rows),
        "scored": len(scores),
        "quality_bp": sum(scores) // len(scores) if scores else None,
        "timed": len(times),
        "model_calls": len(calls),
        "usage_known": usage_known,
        "unpriced": len(calls) - len(costs),
        "known_cost_nusd": known,
        "cost_nusd": known if complete else None,
        "cost_per_success_nusd": _ceil_ratio(known, successes) if complete else None,
    }
    for percentile in (50, 95, 99):
        index = (percentile * len(times) - 1) // 100
        result[f"p{percentile}_ms"] = times[index] if times else None
    for field in _TOKENS:
        result[field] = (
            sum(getattr(call, field) for call in calls)
            if calls and usage_known == len(calls)
            else None
        )
    return result


def summarize(events: Iterable[Event]) -> Dict[str, Any]:
    """Aggregate a ledger window, rejecting invalid events or mixed tenants.

    Each event counts once. Only explicit errors enter error_bp (rounded up).
    Quality averages scored events (rounded down), latency uses nearest ranks
    of timed events. Model comparisons include model calls only. Charge per
    successful call includes failed attempts and rounds up to whole nanoUSD.
    No model calls or incomplete coverage leaves usage or charge totals null.
    Windows are limited to 100,000 events and 1,000 distinct IDs in each
    dimension. Oversized windows raise ValueError without returning partial data.
    """
    rows = list(islice(events, _MAX_ROWS + 1))
    if len(rows) > _MAX_ROWS:
        raise ValueError("Observe window exceeds 100000 events")
    if any(type(row) is not Event for row in rows):
        raise ValueError("expected Observe events")
    tenant = rows[0].tenant if rows else None
    if any(row.tenant != tenant for row in rows):
        raise ValueError("expected one Observe tenant")
    report = _metrics(rows)
    for field in ("kind", "producer", "agent", "workflow", "model", "tool"):
        groups: Dict[str, List[Event]] = defaultdict(list)
        for row in rows:
            if field == "model" and row.kind != "model":
                continue
            key = getattr(row, field)
            if key:
                groups[key].append(row)
                if len(groups) > _MAX_GROUPS:
                    raise ValueError("Observe dimension exceeds 1000 groups")
        report["by_" + field] = {key: _metrics(groups[key]) for key in sorted(groups)}
    return report


def alerts(
    current: Mapping[str, Any],
    baseline: Optional[Mapping[str, Any]] = None,
    *,
    min_quality_bp: Optional[int] = None,
    max_error_bp: Optional[int] = None,
    max_p95_ms: Optional[int] = None,
    max_cost_nusd: Optional[int] = None,
    max_quality_drop_bp: Optional[int] = None,
) -> List[str]:
    """Check inclusive limits against summarize outputs. Missing metrics alert.

    Return ordered codes. Invalid thresholds and cross-tenant comparisons
    raise ValueError. Omitted limits disable their corresponding checks.
    """
    previous = baseline or {}
    if (
        current.get("tenant")
        and previous.get("tenant")
        and current["tenant"] != previous["tenant"]
    ):
        raise ValueError("cannot compare Observe tenants")
    bp_limits = (min_quality_bp, max_error_bp, max_quality_drop_bp)
    for limit in (*bp_limits, max_p95_ms, max_cost_nusd):
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("invalid Observe threshold")
    if any(limit is not None and limit > 10000 for limit in bp_limits):
        raise ValueError("invalid Observe basis points")

    codes: List[str] = []
    quality = current.get("quality_bp")
    if min_quality_bp is not None or max_quality_drop_bp is not None:
        if type(quality) is not int:
            codes.append("quality_missing")
        elif min_quality_bp is not None and quality < min_quality_bp:
            codes.append("quality_low")
    for key, limit, missing, exceeded in (
        ("error_bp", max_error_bp, "error_missing", "error_high"),
        ("p95_ms", max_p95_ms, "latency_missing", "latency_high"),
        ("cost_nusd", max_cost_nusd, "cost_missing", "budget_exceeded"),
    ):
        if limit is None:
            continue
        value = current.get(key)
        if type(value) is not int:
            codes.append(missing)
        elif value > limit:
            codes.append(exceeded)
    if max_quality_drop_bp is not None:
        reference = previous.get("quality_bp")
        if type(reference) is not int:
            codes.append("baseline_missing")
        elif type(quality) is int and reference - quality > max_quality_drop_bp:
            codes.append("quality_drop")
    return codes


# Derive the allowlist from the schema, never from caller-provided keys.
_SERIES = tuple(key for key in _metrics([]) if key not in ("tenant", "status_counts"))


def prometheus(report: Mapping[str, Any]) -> str:
    """Export fixed, unlabeled window gauges. NaN denotes missing evidence."""
    lines = []
    for key in _SERIES:
        value = report.get(key)
        lines.append(f"maple_observe_{key} {value if type(value) is int else 'NaN'}\n")
    return "".join(lines)
