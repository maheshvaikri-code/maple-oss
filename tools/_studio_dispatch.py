"""Single-host Studio dispatch. Receivers must deduplicate ambiguous sends by ID."""

from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Callable, Iterator

from tools._studio_control_store import _code, _identifier, _private, _timestamp

_WINDOW = 200
_BACKLOG = 1000
_LEASE_MS = 30_000
_REQUEST_MS = 300_000
_MAX_CLOCK = 253402300799999 - _REQUEST_MS
_SCHEMA = (
    "CREATE TABLE state(scope TEXT PRIMARY KEY NOT NULL,clock INTEGER NOT NULL,"
    "checkpoint TEXT CHECK(length(checkpoint)<=65536))",
    "CREATE TABLE jobs(id TEXT PRIMARY KEY NOT NULL,cluster TEXT NOT NULL,"
    "at INTEGER NOT NULL,code TEXT NOT NULL,status TEXT NOT NULL,"
    "tries INTEGER NOT NULL DEFAULT 0 CHECK(tries BETWEEN 0 AND 3),"
    "due INTEGER,claim TEXT UNIQUE,request TEXT UNIQUE,author TEXT,expires INTEGER,"
    "CHECK(claim IS NULL OR (due IS NOT NULL AND tries>0)),"
    "CHECK((request IS NULL AND author IS NULL AND expires IS NULL) OR "
    "(request IS NOT NULL AND author IS NOT NULL AND expires IS NOT NULL AND due IS "
    "NULL)))",
    "CREATE INDEX ready ON jobs(due)",
    "CREATE TABLE audit(request TEXT PRIMARY KEY NOT NULL,id TEXT NOT NULL,"
    "cluster TEXT NOT NULL,author TEXT NOT NULL,reviewer TEXT NOT NULL "
    "CHECK(author<>reviewer),"
    "decision TEXT NOT NULL CHECK(decision IN ('allow','deny')),at INTEGER NOT NULL)",
)


def _cluster(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch("[a-z][a-z0-9-]{0,31}", value))


def _notification(item: dict | sqlite3.Row) -> bool:
    return (
        _identifier(item["id"])
        and _code(item["code"])
        and item["code"] != "pause"
        and item["status"] in ("warning", "critical", "resolved", "reminder")
    )


def _validate(entries: list[dict], now: int) -> None:
    if not isinstance(entries, list) or len(entries) > _WINDOW:
        raise ValueError("Invalid outbox size")
    seen: set[str] = set()
    for item in entries:
        if (
            not isinstance(item, dict)
            or set(item) != {"id", "cluster", "at", "code", "status"}
            or not _notification(item)
            or item["id"] in seen
            or not _cluster(item["cluster"])
            or not _timestamp(item["at"], now)
        ):
            raise ValueError("Invalid outbox notification")
        seen.add(item["id"])
        now = item["at"]


def _new(entries: list[dict], checkpoint: str | None, now: int) -> list[dict]:
    if checkpoint is None:
        return entries
    if not isinstance(checkpoint, str) or len(checkpoint) > 65536:
        raise ValueError("Invalid queue checkpoint")
    previous = json.loads(checkpoint)
    _validate(previous, now)
    old = {item["id"] for item in previous}
    index = next(
        (i for i, item in enumerate(entries) if item["id"] in old), len(entries)
    )
    # A Store snapshot can only prepend rows and truncate its oldest tail.
    if index == _WINDOW or (entries[:index] + previous)[:_WINDOW] != entries:
        raise ValueError("Outbox gap or conflicting history: reconcile the queue")
    return entries[:index]


def _validate_active(db: sqlite3.Connection, clock: int) -> None:
    for row in db.execute(
        "SELECT id,cluster,at,code,status,tries,due,claim,request,author,expires "
        "FROM jobs WHERE request IS NOT NULL OR claim IS NOT NULL LIMIT 1001"
    ):
        if (
            not _notification(row)
            or not _cluster(row["cluster"])
            or not _timestamp(row["at"], clock)
            or not _timestamp(row["tries"], 3)
            or not row["tries"]
        ):
            raise ValueError("Invalid active notification")
        if row["request"] is not None:
            if (
                not _identifier(row["request"])
                or not _identifier(row["author"])
                or row["claim"] is not None
                or row["due"] is not None
                or not _timestamp(row["expires"], clock + _REQUEST_MS)
                or row["expires"] <= clock
            ):
                raise ValueError("Invalid pending retry")
        elif (
            not _identifier(row["claim"])
            or not _timestamp(row["due"], clock + _LEASE_MS)
            or row["due"] <= clock
        ):
            raise ValueError("Invalid delivery claim")


class Queue:
    """Thread/process-safe per operator-provided roster and receiver fingerprint."""

    def __init__(self, path: Path, scope: str) -> None:
        if (
            os.name != "posix"
            or not isinstance(scope, str)
            or not 1 <= len(scope) <= 256
            or not scope.isascii()
            or not scope.isprintable()
            or not scope.strip()
        ):
            raise ValueError("Expected private POSIX queue and scope fingerprint")
        self.path = path.absolute()
        self._scope = scope
        with self._transaction(initialize=True):
            pass

    @contextmanager
    def _transaction(
        self,
        now: int | Callable[[], int] = 0,
        *,
        initialize: bool = False,
        complete: bool = False,
    ) -> Iterator[tuple[sqlite3.Connection, int]]:
        try:
            _private(self.path.parent, directory=True)
            if initialize:
                try:
                    os.close(
                        os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                    )
                except FileExistsError:
                    pass
            _private(self.path)
            for suffix in ("-journal", "-wal", "-shm"):
                try:
                    _private(Path(str(self.path) + suffix))
                except FileNotFoundError:
                    pass
            with closing(
                sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)
            ) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("BEGIN IMMEDIATE")
                schema = tuple(
                    row[0]
                    for row in db.execute(
                        "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER "
                        "BY rowid LIMIT 5"
                    )
                )
                if not schema and initialize:
                    for sql in _SCHEMA:
                        db.execute(sql)
                    db.execute("INSERT INTO state VALUES (?,0,NULL)", (self._scope,))
                elif schema != _SCHEMA:
                    raise ValueError("Invalid delivery schema")
                state = db.execute("SELECT scope,clock FROM state LIMIT 2").fetchall()
                if (
                    len(state) != 1
                    or state[0][0] != self._scope
                    or not _timestamp(state[0][1], _MAX_CLOCK)
                ):
                    raise ValueError("Invalid delivery scope or clock")
                _validate_active(db, state[0][1])
                # Capture wall time only after BEGIN IMMEDIATE has serialized clients.
                if callable(now):
                    now = now()
                if not (initialize or complete):
                    if not _timestamp(now, _MAX_CLOCK) or now < state[0][1]:
                        raise ValueError("Invalid or stale queue clock")
                    db.execute("UPDATE state SET clock=?", (now,))
                    db.execute(
                        "UPDATE jobs SET request=NULL,author=NULL,expires=NULL WHERE "
                        "expires<=?",
                        (now,),
                    )
                    db.execute(
                        "UPDATE jobs SET claim=NULL,due=CASE WHEN tries<3 THEN due "
                        "END WHERE claim IS NOT NULL AND due<=?",
                        (now,),
                    )
                yield db, now
        except (OSError, sqlite3.Error, RecursionError, OverflowError) as exc:
            raise ValueError("Cannot access private delivery queue") from exc

    def ingest(self, entries: list[dict], now: int | Callable[[], int]) -> None:
        """Append a newest-first Store snapshot atomically or signal pressure/gap."""
        with self._transaction(now) as (db, now):
            _validate(entries, now)
            checkpoint = db.execute("SELECT checkpoint FROM state").fetchone()[0]
            fresh = _new(entries, checkpoint, now)
            if (
                db.execute("SELECT count(*) FROM jobs").fetchone()[0] + len(fresh)
                > _BACKLOG
            ):
                raise ValueError("Delivery queue full")
            db.executemany(
                "INSERT INTO jobs(id,cluster,at,code,status,due) VALUES (:id,"
                ":cluster,:at,:code,:status,:at)",
                reversed(fresh),
            )
            if fresh or checkpoint is None:
                db.execute("UPDATE state SET checkpoint=?", (json.dumps(entries),))

    def deliver(
        self, send: Callable[[dict], None], now: int | Callable[[], int]
    ) -> str:
        """Claim one attempt. Use a sender deadline shorter than the 30s lease."""
        token = secrets.token_hex(16)
        with self._transaction(now) as (db, now):
            row = db.execute(
                "SELECT id,cluster,at,code,status,tries FROM jobs INDEXED BY ready "
                "WHERE due<=? AND "
                "claim IS NULL ORDER BY due,rowid LIMIT 1",
                (now,),
            ).fetchone()
            if row is None:
                return "idle"
            item = dict(row)
            tries = item.pop("tries") + 1
            _validate([item], now)
            db.execute(
                "UPDATE jobs SET claim=?,tries=?,due=? WHERE id=?",
                (token, tries, now + _LEASE_MS, row["id"]),
            )
        try:
            send(item)
        except OSError:
            result = "retry" if tries < 3 else "dead"
        except ValueError:
            result = "dead"
        else:
            result = "sent"
        # Other clients may have advanced the clock or reclaimed this job.
        with self._transaction(complete=True) as (db, _):
            if result == "sent":
                changed = db.execute("DELETE FROM jobs WHERE claim=?", (token,))
            else:
                delay = 1000 * 2 ** (tries - 1) if result == "retry" else None
                changed = db.execute(
                    "UPDATE jobs SET claim=NULL,due=(SELECT clock FROM state)+? "
                    "WHERE claim=?",
                    (delay, token),
                )
            return result if changed.rowcount else "idle"

    def report(self, cluster: str, now: int | Callable[[], int]) -> dict:
        """Return local counts and quarantine without operator identities."""
        if not _cluster(cluster):
            raise ValueError("Invalid delivery cluster")
        with self._transaction(now) as (db, now):
            counts = dict(queued=0, inflight=0, dead=0)
            dead = []
            for row in db.execute(
                "SELECT id,code,status,request,expires,claim,due FROM jobs WHERE "
                "cluster=? ORDER BY rowid",
                (cluster,),
            ):
                if row["due"] is not None:
                    counts["inflight" if row["claim"] else "queued"] += 1
                    continue
                if not _notification(row) or (
                    row["request"] is not None
                    and (
                        not _identifier(row["request"])
                        or not _timestamp(row["expires"], now + _REQUEST_MS)
                    )
                ):
                    raise ValueError("Invalid quarantined notification")
                pending = (
                    dict(id=row["request"], expires=row["expires"])
                    if row["request"]
                    else None
                )
                dead.append(
                    dict(
                        id=row["id"],
                        code=row["code"],
                        status=row["status"],
                        pending=pending,
                    )
                )
            counts["dead"] = len(dead)
            return dict(counts=counts, dead=dead)

    def command(
        self,
        cluster: str,
        role: str,
        member: str,
        body: dict,
        now: int | Callable[[], int],
    ) -> None:
        """Request or decide one retry cycle using server-authenticated identities."""
        if (
            not _cluster(cluster)
            or not _identifier(member)
            or not isinstance(body, dict)
            or set(body) != {"op", "id"}
            or not _identifier(body["id"])
        ):
            raise ValueError("Invalid delivery command")
        op, key = body["op"], body["id"]
        with self._transaction(now) as (db, now):
            if role == "author" and op == "requeue":
                if db.execute(
                    "UPDATE jobs SET request=?,author=?,expires=? WHERE cluster=? "
                    "AND id=? AND due IS NULL AND request IS NULL",
                    (secrets.token_hex(16), member, now + _REQUEST_MS, cluster, key),
                ).rowcount:
                    return
            elif role == "reviewer" and op in ("allow", "deny"):
                if db.execute(
                    "INSERT INTO audit SELECT request,id,cluster,author,?,?,? FROM "
                    "jobs WHERE cluster=? AND request=? AND author<>? AND expires>?",
                    (member, op, now, cluster, key, member, now),
                ).rowcount:
                    db.execute(
                        "UPDATE jobs SET request=NULL,author=NULL,expires=NULL,due=?,"
                        "tries=CASE WHEN ?='allow' THEN 0 ELSE tries END WHERE "
                        "request=?",
                        (now if op == "allow" else None, op, key),
                    )
                    db.execute(
                        "DELETE FROM audit WHERE rowid<=(SELECT rowid FROM audit "
                        "ORDER BY rowid DESC LIMIT 1 OFFSET 200)"
                    )
                    return
        raise ValueError("Unauthorized, unavailable or expired delivery request")
