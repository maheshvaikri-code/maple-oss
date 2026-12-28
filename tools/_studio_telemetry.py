"""Bounded, content-free operations view of one workspace's Observe ledger."""

from __future__ import annotations

from collections import Counter
from typing import Any

from maple._http_contract import decode_object
from maple.observe import Event, Ledger, summarize
from maple.observe.contract import _END_MS, _integer
from maple.observe.ledger import _MAX_ROWS

_MINUTES = 15
_WINDOW = _MINUTES * 60_000
_TRACES = 20
_SPANS = 40
_SAFE = 2**53 - 1


def _cycles(events: list[Event], counts: Counter[str]) -> set[str]:
    """Mark cycle members without recursing or guessing between duplicate IDs."""
    parents = {e.event_id: e.parent_id for e in events if counts[e.event_id] == 1}
    result: set[str] = set()
    while parents:
        start, key = parents.popitem()
        path = {start: 0}
        while key in parents:
            path[key] = len(path)
            key = parents.pop(key)
        if key in path:
            result.update(list(path)[path[key] :])
    return result


def _trace(key: str, events: list[Event]) -> dict[str, Any]:
    counts = Counter(e.event_id for e in events)
    cycles = _cycles(events, counts)
    spans = []
    for event in events[-_SPANS:]:
        parent = event.parent_id
        if not parent:
            link = "root"
        elif counts[parent] == 0:
            link = "missing"
        elif counts[parent] > 1:
            link = "ambiguous"
        elif event.event_id in cycles:
            link = "cycle"
        else:
            link = "linked"
        spans.append(
            dict(
                id=event.event_id,
                producer=event.producer,
                parent=parent,
                link=link,
                at=event.timestamp_ms,
                agent=event.agent,
                workflow=event.workflow,
                kind=event.kind,
                status=event.status,
                duration_ms=event.duration_ms,
            )
        )
    return dict(
        id=key,
        errors=sum(e.status == "error" for e in events),
        truncated=len(events) > _SPANS,
        spans=spans,
    )


def _scores(groups: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for name, metrics in groups.items():
        tokens = metrics["prompt_tokens"]
        cost = metrics["cost_nusd"]
        rows.append(
            dict(
                name=name,
                count=metrics["count"],
                scored=metrics["scored"],
                quality_bp=metrics["quality_bp"],
                errors=metrics["errors"],
                p95_ms=metrics["p95_ms"],
                missing_rates=metrics["unpriced"],
                tokens=(
                    None
                    if tokens is None
                    else str(tokens + metrics["completion_tokens"])
                ),
                cost_nusd=None if cost is None else str(cost),
            )
        )
    return rows


def telemetry(ledger: Ledger, tenant: str, now_ms: int) -> dict[str, Any]:
    """Read (now minus 15 minutes, now] and total occupancy in one snapshot."""
    if ledger.tenant != tenant:
        raise ValueError("Observe tenant mismatch")
    _integer(now_ms, _END_MS - 1)
    start = now_ms - _WINDOW + 1
    events = []
    with ledger._transaction() as (db, floor, capacity):
        _integer(floor, _END_MS)
        _integer(capacity, _MAX_ROWS)
        used = db.execute("SELECT count(*) FROM events").fetchone()[0]
        if not capacity or used > _MAX_ROWS:
            raise ValueError("Invalid Observe capacity")
        rows = db.execute(
            """SELECT producer,event_id,timestamp_ms,payload FROM events
               WHERE timestamp_ms>=? AND timestamp_ms<=?
               ORDER BY timestamp_ms,producer,event_id""",
            (max(start, 0), now_ms),
        )
        for producer, event_id, at, raw in rows:
            if not isinstance(raw, str) or len(raw) > 8192:
                raise ValueError("Invalid Observe record")
            event = Event.from_dict(decode_object(raw.encode(), max_depth=1))
            if (
                event.tenant != tenant
                or at < floor
                or (event.producer, event.event_id, event.timestamp_ms)
                != (producer, event_id, at)
            ):
                raise ValueError("Observe record mismatch")
            if event.duration_ms is not None:
                _integer(event.duration_ms, _SAFE)
            events.append(event)
    report = summarize(events)
    _integer(report["retries"], _SAFE)
    tokens = report["prompt_tokens"]
    if tokens is not None:
        tokens = str(tokens + report["completion_tokens"])
    cost = report["cost_nusd"]
    minutes = None
    if used >= capacity:
        minutes = 0
    elif events and floor <= start:
        minutes = ((capacity - used) * _MINUTES + len(events) - 1) // len(events)
    groups: dict[str, list[Event]] = {}
    truncated = False
    for event in reversed(events):
        if event.trace_id not in groups and len(groups) >= _TRACES:
            truncated = True
            continue
        groups.setdefault(event.trace_id, []).append(event)
    return dict(
        partial=floor > start,
        evaluations={
            dim: _scores(report["by_" + dim]) for dim in ("agent", "workflow")
        },
        events=len(events),
        errors=report["errors"],
        retries=report["retries"],
        p95_ms=report["p95_ms"],
        tokens=tokens,
        cost_nusd=str(cost) if cost is not None else None,
        used=used,
        capacity=capacity,
        minutes_left=minutes,
        traces_truncated=truncated,
        traces=[_trace(key, rows[::-1]) for key, rows in groups.items()],
    )
