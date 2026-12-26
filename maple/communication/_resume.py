# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private, single-route durable inbox. See docs/resumable-streams.md."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass
from pathlib import Path
from typing import Iterator, Optional

from maple._sqlite_schema import schema
from maple.autonomy.observability import SpanRecorder, TraceSpan
from maple.core.message import Message
from maple.monitoring.distributed import _identifier, start_remote_span, trace_metadata


@dataclass(frozen=True)
class Route:
    sender: str
    receiver: str
    workspace: str
    stream: str

    def __post_init__(self) -> None:
        for name in (self.sender, self.receiver, self.workspace, self.stream):
            if type(name) is not str or not re.fullmatch("[a-zA-Z0-9_-]{1,128}", name):
                raise ValueError("invalid route identifier")

    def message(self, sequence: int, text: str, span: TraceSpan) -> Message:
        _validate(sequence, text)
        return Message(
            "RESUME_CHUNK_V1",
            sender=self.sender,
            receiver=self.receiver,
            payload={
                "workspace": self.workspace,
                "stream": self.stream,
                "sequence": sequence,
                "text": text,
            },
            metadata=trace_metadata(span),
        )


def _validate(sequence: object, text: object) -> None:
    if type(sequence) is not int or not 1 <= sequence < 2**63:
        raise ValueError("expected a positive signed 64-bit sequence")
    if type(text) is not str or len(text) > 16384 or len(text.encode()) > 16384:
        raise ValueError("expected at most 16 KiB of UTF-8 text")


@dataclass(frozen=True)
class Chunk:
    route: Route
    sequence: int
    text: str
    trace: str
    span: str


class Inbox:
    """Thread-safe local spool. The caller authenticates and authorizes the route."""

    def __init__(self, path: Path, route: Route, *, window: int = 256) -> None:
        if type(window) is not int or not 1 <= window <= 4096:
            raise ValueError("invalid replay window")
        if str(path) in ("", ":memory:") or type(route) is not Route:
            raise ValueError("expected a local database file and route")
        self._path = Path(path).resolve()
        self._route = route
        self._window = window
        with self._transaction(initialize=True) as db:
            fresh = schema(
                db,
                """CREATE TABLE IF NOT EXISTS progress (
                id INTEGER PRIMARY KEY CHECK(id=1),
                sender TEXT NOT NULL, receiver TEXT NOT NULL,
                workspace TEXT NOT NULL, stream TEXT NOT NULL,
                capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 4096),
                cursor INTEGER NOT NULL CHECK(cursor >= 0),
                tail INTEGER NOT NULL CHECK(tail BETWEEN cursor AND cursor+capacity)
            )""",
                """CREATE TABLE IF NOT EXISTS chunks (
                slot INTEGER PRIMARY KEY CHECK(slot BETWEEN 0 AND 4095),
                sequence INTEGER NOT NULL UNIQUE CHECK(sequence > 0),
                body TEXT NOT NULL CHECK(length(CAST(body AS BLOB)) <= 16384),
                trace TEXT NOT NULL CHECK(length(trace)=32),
                span TEXT NOT NULL CHECK(length(span)=32)
            )""",
                create=True,
            )
            if fresh:
                db.execute(
                    "INSERT INTO progress VALUES (1,?,?,?,?,?,0,0) "
                    "ON CONFLICT(id) DO NOTHING",
                    (*astuple(route), window),
                )
            self._state(db)

    @contextmanager
    def _transaction(self, *, initialize: bool = False) -> Iterator[sqlite3.Connection]:
        uri = self._path.as_uri() + ("?mode=rwc" if initialize else "?mode=rw")
        with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db, db:
            db.execute("PRAGMA synchronous = FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db

    def _state(self, db: sqlite3.Connection) -> tuple[int, int]:
        row = db.execute(
            """SELECT cursor, tail FROM progress WHERE id=1 AND sender=?
               AND receiver=? AND workspace=? AND stream=? AND capacity=?""",
            (*astuple(self._route), self._window),
        ).fetchone()
        if row is None:
            raise ValueError("inbox route or capacity mismatch")
        return row[0], row[1]

    def cursor(self) -> int:
        with self._transaction() as db:
            return self._state(db)[0]

    def _read(self, db: sqlite3.Connection, sequence: int) -> Chunk:
        row = db.execute(
            "SELECT body, trace, span FROM chunks WHERE sequence=?", (sequence,)
        ).fetchone()
        if row is None:
            raise ValueError("missing or expired chunk")
        return Chunk(self._route, sequence, *row)

    def ingest(self, authenticated_peer: str, message: Message) -> bool:
        """Commit an authenticated chunk or return False for a retained retry."""
        route = self._route
        data = message.payload
        if (
            authenticated_peer != route.sender
            or message.sender != route.sender
            or message.receiver != route.receiver
            or message.message_type != "RESUME_CHUNK_V1"
            or type(data) is not dict
            or data.keys() != {"workspace", "stream", "sequence", "text"}
            or data["workspace"] != route.workspace
            or data["stream"] != route.stream
        ):
            raise ValueError("unexpected sender, route or message shape")
        sequence, text = data["sequence"], data["text"]
        _validate(sequence, text)
        context = (
            message.metadata.get("mapleTrace")
            if type(message.metadata) is dict
            else None
        )
        if type(context) is not dict or context.keys() != {"trace", "span"}:
            raise ValueError("missing or malformed trace link")
        trace, span = _identifier(context["trace"]), _identifier(context["span"])
        with self._transaction() as db:
            cursor, tail = self._state(db)
            if sequence <= tail:
                if self._read(db, sequence) != Chunk(
                    route, sequence, text, trace, span
                ):
                    raise ValueError("conflicting replay")
                return False
            if sequence != tail + 1:
                raise ValueError("sequence gap")
            if tail - cursor == self._window:
                raise BufferError("acknowledge pending chunks before retrying")
            db.execute(
                """INSERT INTO chunks VALUES (?,?,?,?,?) ON CONFLICT(slot)
                   DO UPDATE SET sequence=excluded.sequence, body=excluded.body,
                   trace=excluded.trace, span=excluded.span""",
                (sequence % self._window, sequence, text, trace, span),
            )
            db.execute("UPDATE progress SET tail=? WHERE id=1", (sequence,))
            return True

    def pending(self, recorder: SpanRecorder) -> Optional[tuple[Chunk, TraceSpan]]:
        """Open a linked delivery attempt without changing the durable cursor."""
        with self._transaction() as db:
            cursor, tail = self._state(db)
            if cursor == tail:
                return None
            chunk = self._read(db, cursor + 1)
        metadata = {"mapleTrace": {"trace": chunk.trace, "span": chunk.span}}
        span = start_remote_span(recorder, "stream.consume", metadata).unwrap()
        return chunk, span

    def ack(self, chunk: Chunk) -> bool:
        """Advance exactly one position after a successful consumer effect."""
        _validate(chunk.sequence, chunk.text)
        with self._transaction() as db:
            cursor, tail = self._state(db)
            if chunk.sequence > min(cursor + 1, tail):
                raise ValueError("out of order acknowledgement")
            if self._read(db, chunk.sequence) != chunk:
                raise ValueError("acknowledgement does not match retained chunk")
            if chunk.sequence <= cursor:
                return False
            db.execute("UPDATE progress SET cursor=? WHERE id=1", (chunk.sequence,))
            return True
