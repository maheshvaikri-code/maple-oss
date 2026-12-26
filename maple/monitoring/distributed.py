# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in trace links and local evaluation accounting for authenticated peers."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator, Mapping, Optional

from maple._sqlite_schema import schema
from maple.autonomy.evaluation import EvalResult
from maple.autonomy.observability import Error, SpanRecorder, TraceSpan
from maple.core.result import Result

__all__ = [
    "EvaluationLedger",
    "evaluation_frame",
    "start_remote_span",
    "trace_metadata",
]

_MAX_SEQUENCE = 2**63 - 1
_MAX_PRODUCERS = 1024
_MAX_WINDOW = 4096


def _identifier(value: object) -> str:
    if type(value) is not str or not re.fullmatch("[0-9a-f]{32}", value):
        raise ValueError("expected a lowercase 32-digit hexadecimal identifier")
    return value


def trace_metadata(
    span: TraceSpan, metadata: Optional[Mapping[str, object]] = None
) -> dict[str, object]:
    """Return a shallow metadata copy with only validated IDs in mapleTrace."""
    if metadata is not None and not isinstance(metadata, dict):
        raise ValueError("expected a metadata dictionary")
    return {
        **(metadata or {}),
        "mapleTrace": {
            "trace": _identifier(span.trace_id),
            "span": _identifier(span.span_id),
        },
    }


def start_remote_span(
    recorder: SpanRecorder, name: str, metadata: Mapping[str, object]
) -> Result[TraceSpan, Error]:
    """Link an authenticated hop. Invalid context raises before recording."""
    context = metadata.get("mapleTrace") if isinstance(metadata, dict) else None
    if type(context) is not dict or context.keys() != {"trace", "span"}:
        raise ValueError("expected mapleTrace with trace and span identifiers")
    return recorder.start_span(
        name,
        trace_id=_identifier(context["trace"]),
        attributes={"remote_span_id": _identifier(context["span"])},
    )


def _outcome(sequence: object, passed: object) -> tuple[int, bool]:
    if type(sequence) is not int or not 1 <= sequence <= _MAX_SEQUENCE:
        raise ValueError("expected positive signed 64-bit sequence")
    if type(passed) is not bool:
        raise ValueError("expected boolean passed flag")
    return sequence, passed


def evaluation_frame(sequence: int, result: EvalResult) -> dict[str, object]:
    """Project a local result onto its positive sequence and pass flag."""
    sequence, passed = _outcome(sequence, result.passed)
    return {"sequence": sequence, "passed": passed}


def _valid_producer(value: object) -> bool:
    return type(value) is str and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value))


class EvaluationLedger:
    """Thread-safe single-host campaign ledger for a fixed roster of producers.

    Use a private local file, 1–1024 unique producer IDs and a replay window
    of 1–4096 per producer. Invalid inputs raise ValueError. SQLite errors
    propagate to the collector, which must only acknowledge committed frames.
    """

    def __init__(
        self, path: Path, producers: tuple[str, ...], *, window: int = 256
    ) -> None:
        if type(window) is not int or not 1 <= window <= _MAX_WINDOW:
            raise ValueError("invalid replay window")
        if (
            not isinstance(producers, (tuple, list))
            or not 1 <= len(producers) <= _MAX_PRODUCERS
            or any(not _valid_producer(p) for p in producers)
            or len(set(producers)) != len(producers)
        ):
            raise ValueError("invalid producer roster")
        if str(path) in ("", ":memory:"):
            raise ValueError("expected a persistent campaign file")
        self._path = Path(path).resolve()
        with self._writer() as db:
            fresh = schema(
                db,
                """CREATE TABLE IF NOT EXISTS producers (
                    id TEXT PRIMARY KEY NOT NULL,
                    replay_window INTEGER NOT NULL CHECK (replay_window > 0),
                    cursor INTEGER NOT NULL DEFAULT 0 CHECK (cursor >= 0),
                    passed INTEGER NOT NULL DEFAULT 0
                        CHECK (passed BETWEEN 0 AND cursor)
                )""",
                """CREATE TABLE IF NOT EXISTS outcomes (
                    producer TEXT NOT NULL REFERENCES producers(id),
                    slot INTEGER NOT NULL CHECK (slot >= 0),
                    sequence INTEGER NOT NULL CHECK (sequence > 0),
                    passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
                    PRIMARY KEY (producer, slot)
                ) WITHOUT ROWID""",
                create=True,
            )
            roster = dict(db.execute("SELECT id, replay_window FROM producers"))
            if fresh:
                db.executemany(
                    "INSERT INTO producers (id, replay_window) VALUES (?, ?)",
                    ((p, window) for p in producers),
                )
            elif roster != dict.fromkeys(producers, window):
                raise ValueError("campaign roster or replay window mismatch")

    @contextmanager
    def _writer(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._path, timeout=5)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            # Serialize writers before reading the cursor, including on restart.
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _state(db: sqlite3.Connection, producer: str) -> tuple[int, int]:
        if not _valid_producer(producer):
            raise ValueError("invalid producer")
        row = db.execute(
            "SELECT cursor, replay_window FROM producers WHERE id = ?", (producer,)
        ).fetchone()
        if row is None:
            raise ValueError("unknown producer")
        return row[0], row[1]

    def cursor(self, producer: str) -> int:
        """Return the highest contiguous committed sequence, initially zero."""
        with closing(sqlite3.connect(self._path)) as db:
            return self._state(db, producer)[0]

    def record(self, producer: str, frame: Mapping[str, object]) -> bool:
        """Commit once, returning False for an identical retained replay."""
        if type(frame) is not dict or frame.keys() != {"sequence", "passed"}:
            raise ValueError("expected only sequence and passed")
        sequence, passed = _outcome(frame["sequence"], frame["passed"])
        with self._writer() as db:
            cursor, window = self._state(db, producer)
            slot = sequence % window
            if sequence > cursor + 1:
                raise ValueError("sequence gap")
            if sequence <= cursor:
                row = db.execute(
                    "SELECT sequence, passed FROM outcomes WHERE producer=? AND slot=?",
                    (producer, slot),
                ).fetchone()
                if row is None or row[0] != sequence:
                    raise ValueError("expired replay")
                if row[1] != passed:
                    raise ValueError("conflicting replay")
                return False

            db.execute(
                """INSERT INTO outcomes (producer, slot, sequence, passed)
                   VALUES (?, ?, ?, ?) ON CONFLICT(producer, slot)
                   DO UPDATE SET sequence=excluded.sequence, passed=excluded.passed""",
                (producer, slot, sequence, passed),
            )
            db.execute(
                "UPDATE producers SET cursor=?, passed=passed+? WHERE id=?",
                (sequence, passed, producer),
            )
            return True

    def summary(self) -> dict[str, int]:
        """Count all committed frames, including those outside the replay window."""
        with closing(sqlite3.connect(self._path)) as db:
            rows = db.execute("SELECT cursor, passed FROM producers").fetchall()
        total = sum(row[0] for row in rows)
        passed = sum(row[1] for row in rows)
        return {"total": total, "passed": passed, "failed": total - passed}
