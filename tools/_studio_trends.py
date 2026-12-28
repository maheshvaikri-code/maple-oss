"""Rolling Observe buckets in one workspace ledger snapshot."""

from typing import Any

from maple._http_contract import decode_object
from maple.observe import Event, Ledger
from maple.observe.analytics import _metrics as aggregate
from maple.observe.contract import _END_MS, _identifier, _integer
from maple.observe.ledger import _MAX_ROWS
from tools._studio_comparison import _metrics as project

# Number of buckets and width in milliseconds.
_RANGES = {
    "1h": (12, 300_000),
    "24h": (24, 3_600_000),
    "7d": (7, 86_400_000),
    "30d": (30, 86_400_000),
}


def trends(ledger: Ledger, tenant: str, now_ms: int, body: object) -> dict[str, Any]:
    """Read (start,end] windows. Apply exact ID filters only after validation."""
    if ledger.tenant != tenant:
        raise ValueError("Observe tenant mismatch")
    _integer(now_ms, _END_MS - 1)
    if not isinstance(body, dict) or body.keys() - {"range", "agent", "workflow"}:
        raise ValueError("Invalid trend filters")
    preset = body.get("range")
    if not isinstance(preset, str) or preset not in _RANGES:
        raise ValueError("Invalid trend range")
    for field in ("agent", "workflow"):
        if field in body:
            _identifier(body[field])
    size, width = _RANGES[preset]
    start = now_ms - size * width
    groups: list[list[Event]] = [[] for _ in range(size)]
    with ledger._transaction() as (db, floor, _):
        _integer(floor, _END_MS)
        rows = db.execute(
            """SELECT producer,event_id,timestamp_ms,
                      CASE WHEN length(CAST(payload AS BLOB))<=8192 THEN payload END
                 FROM events WHERE timestamp_ms>? AND timestamp_ms<=? LIMIT ?""",
            (start, now_ms, _MAX_ROWS + 1),
        )
        for index, (producer, key, at, raw) in enumerate(rows):
            if index >= _MAX_ROWS or not isinstance(raw, str):
                raise ValueError("Invalid Observe window")
            event = Event.from_dict(decode_object(raw.encode(), max_depth=1))
            if (
                type(at) is not int
                or at < floor
                or (tenant, producer, key, at)
                != (
                    event.tenant,
                    event.producer,
                    event.event_id,
                    event.timestamp_ms,
                )
            ):
                raise ValueError("Observe record mismatch")
            if ("agent" not in body or body["agent"] == event.agent) and (
                "workflow" not in body or body["workflow"] == event.workflow
            ):
                groups[(at - start - 1) // width].append(event)

    def window(events: list[Event], left: int, right: int) -> dict[str, Any]:
        return dict(
            project(aggregate(events)),
            start_ms=left,
            end_ms=right,
            partial=floor > left + 1,
        )

    return {
        "floor_ms": floor,
        "total": window([event for group in groups for event in group], start, now_ms),
        "buckets": [
            window(group, start + i * width, start + (i + 1) * width)
            for i, group in enumerate(groups)
        ],
    }
