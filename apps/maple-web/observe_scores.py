"""Read-only comparisons over a tenant's deduplicated Observe ledger."""

from typing import Any

from maple.observe import Event, summarize
from maple.observe.contract import _END_MS, _identifier, _integer

_DIMENSIONS = {
    "workflow": "workflow",
    "agent": "agent",
    "model": "model",
    "eval": "agent",
}
_METRICS = (
    "count",
    "errors",
    "scored",
    "quality_bp",
    "timed",
    "p95_ms",
    "usage_known",
    "unpriced",
)
_EXACT = ("prompt_tokens", "completion_tokens", "cost_nusd")
_AUDIT = ("trace_id", "producer", "agent", "kind", "status", "timestamp_ms")
_MAX_WINDOW_MS = 168 * 3600 * 1000
_MIN_SAMPLES = 3


def _metrics(rows: list[Event]) -> dict[str, Any]:
    summary = summarize(rows)
    result = {key: summary[key] for key in _METRICS}
    for key in _EXACT:
        value = summary[key]
        result[key] = None if value is None else str(value)
    return result


def _alerts(
    kind: str, current: dict[str, Any], previous: dict[str, Any], rows: list[Event]
) -> list[str]:
    codes = ["errors"] if current["errors"] else []

    def sufficient(metric: str, field: str) -> bool:
        enough = True
        for label, window in (("baseline", previous), ("current", current)):
            if window[field] < _MIN_SAMPLES:
                codes.append(f"insufficient_{label}_{metric}")
                enough = False
        return enough

    if kind != "eval" or current["timed"] or previous["timed"]:
        if sufficient("timing", "timed"):
            old, new = previous["p95_ms"], current["p95_ms"]
            if new - old >= 10 and new * 4 > old * 5:
                codes.append("p95_regression")
    if current["scored"] or previous["scored"]:
        if (
            sufficient("quality", "scored")
            and previous["quality_bp"] - current["quality_bp"] > 500
        ):
            codes.append("quality_drop")
    if kind == "model":
        if current["usage_known"] < current["count"]:
            codes.append("usage_missing")
        if any(not row.rate_id for row in rows):
            codes.append("pricing_missing")
    return codes


def scorecard(
    events: list[Event], tenant: str, end_ms: int, window_ms: int
) -> dict[str, Any]:
    """Compare adjacent half-open windows. Reject incomplete or out-of-scope reads."""
    _identifier(tenant)
    _integer(end_ms, _END_MS)
    _integer(window_ms, _MAX_WINDOW_MS)
    start = end_ms - 2 * window_ms
    if not window_ms or start < 0:
        raise ValueError("invalid scorecard window")
    if type(events) is not list or len(events) > 100_000:
        raise ValueError("expected up to 100000 ledger events")

    groups = []
    buckets: dict[str, dict[str, tuple[list[Event], list[Event]]]] = {
        kind: {} for kind in _DIMENSIONS
    }
    for event in events:
        if type(event) is not Event or event.tenant != tenant:
            raise ValueError("expected only this tenant's ledger events")
        if not start <= event.timestamp_ms < end_ms:
            raise ValueError("event outside scorecard windows")
        field = _DIMENSIONS.get(event.kind)
        if field is None:
            continue
        entries = buckets[event.kind]
        previous, current = entries.setdefault(getattr(event, field), ([], []))
        if len(entries) > 1000:
            raise ValueError("scorecard dimension exceeds 1000 groups")
        (previous if event.timestamp_ms < end_ms - window_ms else current).append(event)

    for kind, entries in buckets.items():
        for name, (previous, current) in sorted(entries.items()):
            now, before = _metrics(current), _metrics(previous)
            groups.append(
                {
                    "kind": kind,
                    "name": name,
                    "current": now,
                    "previous": before,
                    "alerts": _alerts(kind, now, before, current),
                }
            )

    latest = sorted(
        events,
        key=lambda row: (row.timestamp_ms, row.producer, row.event_id),
        reverse=True,
    )[:50]
    return {
        "tenant": tenant,
        "end_ms": end_ms,
        "window_ms": window_ms,
        "groups": groups,
        "recent": [{key: getattr(row, key) for key in _AUDIT} for row in latest],
    }
