"""An authenticated notification names a durable handoff. Only the DB grants it."""

from __future__ import annotations

from pathlib import Path

import pytest

from maple.autonomy.evaluation import EvalResult
from maple.autonomy.observability import SpanRecorder
from maple.core.message import Message
from maple.durable.coordination import Coordination
from maple.durable.db import DurableError
from maple.monitoring.distributed import (
    EvaluationLedger,
    evaluation_frame,
    start_remote_span,
    trace_metadata,
)
from tests.broker import test_secure_nats as transport
from tests.durable import test_coordination as coordination

secure_url = transport.secure_url
peers = coordination.peers


@pytest.mark.nats
@pytest.mark.durable
@pytest.mark.asyncio
async def test_recover_after_handoff(
    peers: tuple[Coordination, Coordination], secure_url: str, tmp_path: Path
) -> None:
    first, second = peers
    root = SpanRecorder().start_span("submit").unwrap()
    first.checkpoint("ticket", {"state": "ready"}, expected=0)
    transferred = first.handoff("ticket", second.db.user, expected=1)
    notice = Message(
        "TRANSFER",
        sender="alpha",
        receiver="beta",
        payload={"key": "ticket", "version": transferred.version},
        metadata=trace_metadata(root),
    ).with_link("work")
    async with transport.peer("alpha", tmp_path, secure_url) as sender, transport.peer(
        "beta", tmp_path, secure_url
    ) as worker:
        await sender.send(notice)
        task = await worker.receive(transport.EDGE)
        span = start_remote_span(SpanRecorder(), "review", task.metadata).unwrap()
        assert span.trace_id == root.trace_id
        key = task.payload["key"]
        version = task.payload["version"]
        current = second.work(key)
        assert current is not None and current.owner == second.db.user
        assert current.version == version
        with pytest.raises(DurableError, match="FORBIDDEN"):
            first.checkpoint(key, "stale", expected=version)
        second.checkpoint(key, "reviewed", expected=version)
        result = Message(
            "EVALUATION",
            sender="beta",
            receiver="alpha",
            payload=evaluation_frame(1, EvalResult("ticket", True, 1.0)),
            metadata=trace_metadata(span),
        ).with_link("reply")
        db = tmp_path / "results.sqlite"
        for fresh in (True, False):
            await worker.send(result)
            response = await sender.receive(transport.BACK)
            ledger = EvaluationLedger(db, ("beta",))
            assert ledger.record(transport.BACK.sender, response.payload) is fresh
            assert ledger.summary()["passed"] == 1
