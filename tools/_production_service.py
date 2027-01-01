"""Host-supervised production workers and authenticated graph triggers."""

from __future__ import annotations

import hashlib
import json
import re
from time import time
from typing import Any, Mapping

from maple.autonomy.workflow import NodeHandler
from maple.durable import Database, DurableError
from maple.durable.db import invalid_text
from maple.durable.graph_runtime import Deployment, _Stop, serve
from tools._production_gate import control

__all__ = ["event", "schedule", "worker"]


def worker(
    db: Database,
    deployment: Deployment,
    agent: str,
    handlers: Mapping[str, NodeHandler],
    stop: _Stop,
    *,
    lease: int = 30,
    interval: float = 0.5,
    max_steps: int | None = None,
) -> int:
    """Verify enrollment and serve trusted handlers, including while draining."""
    control(db, deployment)
    return serve(
        db,
        deployment,
        agent,
        handlers,
        stop,
        lease=lease,
        interval=interval,
        max_steps=max_steps,
    )


def _submit(
    db: Database,
    deployment: Deployment,
    kind: str,
    source: str,
    key: str,
    inputs: Mapping[str, Any],
) -> str:
    if type(source) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", source):
        raise DurableError("INVALID_TRIGGER")
    control(db, deployment)
    # Guarded runs are keyed by workspace and run ID. Leave version, principal
    # and inputs OUT of the ID so a changed replay conflicts instead of executing.
    graph = deployment.capability.rsplit("@", 1)[0]
    identity = json.dumps([graph, source, key], separators=(",", ":")).encode()
    run_id = f"{kind}-{hashlib.sha256(identity).hexdigest()}"
    deployment.plan.submit(db, run_id, inputs)
    return run_id


def event(
    db: Database,
    deployment: Deployment,
    source: str,
    event_id: str,
    inputs: Mapping[str, Any],
) -> str:
    """Submit one authenticated source event. Acknowledge only after return.

    Retry ambiguous failures with the same source, event ID and exact inputs.
    A changed submission raises RUN_CONFLICT. The host authenticates upstream.
    """
    if (
        type(event_id) is not str
        or not 1 <= len(event_id) <= 512
        or not event_id.strip()
        or invalid_text(event_id)
        or len(event_id.encode()) > 512
    ):
        raise DurableError("INVALID_TRIGGER")
    return _submit(db, deployment, "event", source, event_id, inputs)


def schedule(
    db: Database,
    deployment: Deployment,
    name: str,
    interval: int,
    inputs: Mapping[str, Any],
    stop: _Stop,
    *,
    max_slots: int | None = None,
) -> int:
    """Submit the current UTC slot on startup and each new slot until stopped.

    Use a synchronized host clock and an interval of 1–86400 seconds. Downtime
    skips elapsed slots. Returns acknowledged slots including duplicate receipts.
    Admission and authority errors propagate to the supervisor.
    """
    if (
        type(interval) is not int
        or not 1 <= interval <= 86400
        or (max_slots is not None and (type(max_slots) is not int or max_slots < 1))
        or not isinstance(inputs, Mapping)
        or not callable(getattr(stop, "is_set", None))
        or not callable(getattr(stop, "wait", None))
    ):
        raise DurableError("INVALID_TRIGGER")
    values = dict(inputs)
    count = 0
    last = -1
    while not stop.is_set():
        slot = int(time()) // interval * interval
        if slot > last:
            _submit(db, deployment, "schedule", name, str(slot), values)
            last = slot
            count += 1
            if count == max_slots:
                break
        stop.wait(max(0.0, min(interval, slot + interval - time())))
    return count
