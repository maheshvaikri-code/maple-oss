# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Project a single tenant's recorded requests to a dedicated Observe producer."""

from __future__ import annotations

from ..observe import Event, Ledger
from .runtime import Boundary


def publish(boundary: Boundary, ledger: Ledger, producer: str) -> int:
    """Publish the current snapshot. Replaying committed batches is idempotent."""
    if boundary.tenant != ledger.tenant:
        raise ValueError("tenant mismatch")
    batch = []
    added = 0
    for row in boundary.recorder.snapshot():
        status = row["status"]
        component = row["component"]
        batch.append(
            Event(
                tenant=ledger.tenant,
                producer=producer,
                event_id=row["request_id"],
                trace_id=row["trace_id"],
                timestamp_ms=row["timestamp_ms"],
                duration_ms=row["duration_ms"],
                kind="tool",
                tool="operations." + component,
                agent=component,
                status=(
                    "denied"
                    if status in (401, 403, 429)
                    else "error" if status >= 400 else "ok"
                ),
            )
        )
        if len(batch) == 1000:
            added += ledger.append(batch)
            batch.clear()
    return added + (ledger.append(batch) if batch else 0)
