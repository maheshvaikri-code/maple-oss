"""Resumption after interruptions on both sides of durable ingress."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from threading import Barrier

import pytest

from maple.autonomy.observability import SpanRecorder
from maple.communication._resume import Inbox, Route
from tests.broker import test_secure_nats as transport

secure_url = transport.secure_url
ROUTE = Route("alpha", "beta", "west", "orders")
ROOT = SpanRecorder().start_span("emit", attributes={"user": "private"}).unwrap()


def test_ordered_recovery_and_bounded_retries(tmp_path: Path) -> None:
    path = tmp_path / "inbox.sqlite"
    inbox = Inbox(path, ROUTE, window=2)
    recorder = SpanRecorder()
    first = ROUTE.message(1, "one", ROOT)
    second = ROUTE.message(2, "two", ROOT)
    third = ROUTE.message(3, "three", ROOT)
    assert inbox.pending(recorder) is None
    with pytest.raises(ValueError, match="gap"):
        inbox.ingest("alpha", second)
    assert inbox.ingest("alpha", first)
    assert inbox.ingest("alpha", second)
    with pytest.raises(BufferError):
        inbox.ingest("alpha", third)
    for changed in (
        ROUTE.message(1, "other", ROOT),
        ROUTE.message(1, "one", SpanRecorder().start_span("new").unwrap()),
    ):
        with pytest.raises(ValueError, match="conflict"):
            inbox.ingest("alpha", changed)
    attempt = inbox.pending(recorder)
    assert attempt and attempt[0].text == "one"
    reopened = Inbox(path, ROUTE, window=2)
    replay = reopened.pending(recorder)
    assert replay and replay[0] == attempt[0]
    assert replay[1].span_id != attempt[1].span_id
    with pytest.raises(ValueError, match="order"):
        reopened.ack(replace(replay[0], sequence=2))
    assert reopened.ack(replay[0])
    assert not inbox.ack(attempt[0])
    assert not reopened.ingest("alpha", first)
    assert reopened.ingest("alpha", third)
    with pytest.raises(ValueError, match="expired"):
        reopened.ingest("alpha", first)
    for expected in ("two", "three"):
        item = Inbox(path, ROUTE, window=2).pending(recorder)
        assert item and item[0].text == expected
        assert inbox.ack(item[0])
    assert inbox.pending(recorder) is None
    assert b"private" not in path.read_bytes()


def test_scope_and_identity_isolation(tmp_path: Path) -> None:
    path = tmp_path / "stream"
    inbox = Inbox(path, ROUTE)
    first = ROUTE.message(1, "one", ROOT)
    with pytest.raises(ValueError):
        inbox.ingest("mallory", first)
    with pytest.raises(ValueError):
        Inbox(path, ROUTE, window=1)
    assert inbox.ingest("alpha", first)
    pending = inbox.pending(SpanRecorder())
    assert pending
    for other in (
        replace(ROUTE, sender="other"),
        replace(ROUTE, receiver="other"),
        replace(ROUTE, workspace="east"),
        replace(ROUTE, stream="returns"),
    ):
        with pytest.raises(ValueError):
            Inbox(path, other)
        with pytest.raises(ValueError):
            inbox.ingest("alpha", other.message(1, "one", ROOT))
        with pytest.raises(ValueError):
            inbox.ack(replace(pending[0], route=other))
    assert inbox.cursor() == 0


@pytest.mark.parametrize("bad", [True, 0, -1, 1.0, "1", 2**63])
def test_reject_bad_sequence(tmp_path: Path, bad: object) -> None:
    inbox = Inbox(tmp_path / "inbox", ROUTE)
    frame = ROUTE.message(1, "one", ROOT)
    frame.payload["sequence"] = bad
    with pytest.raises(ValueError):
        inbox.ingest("alpha", frame)
    assert inbox.pending(SpanRecorder()) is None


def test_duplicate_ingest_and_ack_race(tmp_path: Path) -> None:
    path = tmp_path / "stream"
    gate = Barrier(4, timeout=5)

    def deliver(_: int) -> tuple[bool, bool]:
        inbox = Inbox(path, ROUTE)
        gate.wait()
        wrote = inbox.ingest("alpha", ROUTE.message(1, "one", ROOT))
        item = inbox.pending(SpanRecorder())
        assert item
        gate.wait()
        return wrote, inbox.ack(item[0])

    with ThreadPoolExecutor(4) as pool:
        writes, acks = zip(*pool.map(deliver, range(4)))
    assert sum(writes) == sum(acks) == Inbox(path, ROUTE).cursor() == 1


@pytest.mark.nats
@pytest.mark.asyncio
async def test_mtls_resume_and_return_trace(secure_url: str, tmp_path: Path) -> None:
    path = tmp_path / "stream"
    frame = ROUTE.message(1, "🍁", ROOT).with_link("work")
    async with transport.peer("alpha", tmp_path, secure_url) as source:
        async with transport.peer("beta", tmp_path, secure_url) as sink:
            await source.send(frame)
            inbox = Inbox(path, ROUTE)
            assert inbox.ingest(
                transport.EDGE.sender, await sink.receive(transport.EDGE)
            )
            assert inbox.pending(SpanRecorder())
        async with transport.peer("beta", tmp_path, secure_url) as sink:
            await source.send(frame)
            resumed = Inbox(path, ROUTE)
            assert not resumed.ingest(
                transport.EDGE.sender, await sink.receive(transport.EDGE)
            )
            recorder = SpanRecorder()
            item = resumed.pending(recorder)
            assert item
            chunk, span = item
            assert chunk.text == "🍁"
            assert span.trace_id == ROOT.trace_id
            assert span.attributes == {"remote_span_id": ROOT.span_id}
            assert resumed.ack(chunk)
            recorder.finish_span(span.span_id).unwrap()
            back = Route("beta", "alpha", "west", "results")
            await sink.send(back.message(1, "ok", span).with_link("reply"))
            replies = Inbox(tmp_path / "replies", back)
            assert replies.ingest(
                transport.BACK.sender, await source.receive(transport.BACK)
            )
            reply = replies.pending(SpanRecorder())
            assert reply and reply[1].trace_id == ROOT.trace_id
            assert reply[1].attributes == {"remote_span_id": span.span_id}
            assert replies.ack(reply[0])
    assert Inbox(path, ROUTE).cursor() == 1


def test_bad_limits_and_context_leave_no_progress(tmp_path: Path) -> None:
    path = tmp_path / "stream"
    with pytest.raises(ValueError):
        replace(ROUTE, workspace="west\n")
    for window in (0, True, 4097):
        with pytest.raises(ValueError):
            Inbox(path, ROUTE, window=window)
    assert not path.exists()
    inbox = Inbox(path, ROUTE)
    frame = ROUTE.message(1, "🍁" * 4096, ROOT)
    for context in ({}, {"trace": "x", "span": ROOT.span_id}):
        frame.metadata = {"mapleTrace": context}
        with pytest.raises(ValueError):
            inbox.ingest("alpha", frame)
    frame = ROUTE.message(1, "🍁" * 4096, ROOT)
    frame.payload["text"] += "x"
    with pytest.raises(ValueError):
        inbox.ingest("alpha", frame)
    assert inbox.pending(SpanRecorder()) is None
    assert inbox.ingest("alpha", ROUTE.message(1, "🍁" * 4096, ROOT))


def test_interrupted_writes_preserve_cursor_and_slot(tmp_path: Path) -> None:
    path = tmp_path / "stream"
    inbox = Inbox(path, ROUTE, window=1)
    first = ROUTE.message(1, "one", ROOT)
    assert inbox.ingest("alpha", first)
    item = inbox.pending(SpanRecorder())
    assert item
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TRIGGER stop_update BEFORE UPDATE ON progress
                      BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        inbox.ack(item[0])
    reopened = Inbox(path, ROUTE, window=1)
    assert reopened.cursor() == 0
    replay = reopened.pending(SpanRecorder())
    assert replay and replay[0] == item[0]
    with closing(sqlite3.connect(path)) as db:
        db.execute("DROP TRIGGER stop_update")
        db.execute("""CREATE TRIGGER stop_tail BEFORE UPDATE OF tail ON progress
                      BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
    assert reopened.ack(replay[0])
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        reopened.ingest("alpha", ROUTE.message(2, "two", ROOT))
    assert not reopened.ingest("alpha", first)
    assert reopened.pending(SpanRecorder()) is None
