"""Read adjacent Observe windows in one snapshot, exposing only aggregate evidence."""

from typing import Any

from maple._http_contract import decode_object
from maple.observe import Event, Ledger, alerts, summarize
from maple.observe.contract import _END_MS, _integer
from maple.observe.ledger import _MAX_ROWS

_WINDOW = 15 * 60_000
_GROUPS = 20


def _metrics(report: dict[str, Any]) -> dict[str, Any]:
    output = {
        key: report[key]
        for key in (
            "count",
            "scored",
            "timed",
            "errors",
            "quality_bp",
            "model_calls",
            "usage_known",
            "unpriced",
        )
    }
    # Usage, durations and charges can exceed JavaScript's exact integer range.
    for key in ("cost_nusd", "p95_ms"):
        output[key] = None if report[key] is None else str(report[key])
    prompt = report["prompt_tokens"]
    output["tokens"] = (
        None if prompt is None else str(prompt + report["completion_tokens"])
    )
    return output


def compare_windows(ledger: Ledger, tenant: str, now_ms: int) -> dict[str, Any]:
    """Compare (now-30m, now-15m] with (now-15m, now]."""
    if tenant != ledger.tenant:
        raise ValueError("Observe tenant mismatch")
    _integer(now_ms, _END_MS - 1)
    split = now_ms - _WINDOW
    start = split - _WINDOW
    previous: list[Event] = []
    current: list[Event] = []
    with ledger._transaction() as (db, floor, _):
        _integer(floor, _END_MS)
        rows = db.execute(
            """SELECT producer,event_id,timestamp_ms,payload FROM events
               WHERE timestamp_ms>? AND timestamp_ms<=? LIMIT ?""",
            (start, now_ms, _MAX_ROWS + 1),
        )
        for index, (producer, event_id, at, raw) in enumerate(rows):
            if index >= _MAX_ROWS or not isinstance(raw, str) or len(raw) > 8192:
                raise ValueError("Invalid Observe window")
            event = Event.from_dict(decode_object(raw.encode(), max_depth=1))
            if at < floor or (
                event.tenant,
                event.producer,
                event.event_id,
                event.timestamp_ms,
            ) != (tenant, producer, event_id, at):
                raise ValueError("Observe record mismatch")
            (current if at > split else previous).append(event)
    before, after = summarize(previous), summarize(current)
    partial = floor > start + 1
    result: dict[str, Any] = {
        "previous": dict(
            _metrics(before), start_ms=start, end_ms=split, partial=partial
        ),
        "current": dict(
            _metrics(after), start_ms=split, end_ms=now_ms, partial=floor > split + 1
        ),
        "alerts": [] if partial else alerts(after, before, max_quality_drop_bp=0),
    }
    for dimension in ("agent", "workflow"):
        left, right = before["by_" + dimension], after["by_" + dimension]
        names = sorted(left.keys() | right.keys())
        result[dimension + "_total"] = len(names)
        result[dimension] = [
            dict(
                name=name,
                previous=_metrics(left[name]) if name in left else None,
                current=_metrics(right[name]) if name in right else None,
            )
            for name in names[:_GROUPS]
        ]
    return result
