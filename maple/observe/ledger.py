# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local Observe storage. Trust the operator, database and stable POSIX paths.

Use dedicated owner-only directories on a local filesystem with SQLite locking.
Never replace a live file. Backups retain historical metadata independently.
"""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import time
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterable, Iterator, List, Tuple

from maple._sqlite_schema import schema

from .contract import _END_MS, Event, _identifier, _integer

__all__ = ["Ledger"]

_MAX_ROWS = 100000
_MAX_BATCH = 1000


def _private_path(path: Path) -> Path:
    if os.name != "posix":
        raise ValueError("ledger requires POSIX private storage")
    if not isinstance(path, Path) or path.name.lower().endswith(
        ("-journal", "-wal", "-shm")
    ):
        raise ValueError("invalid ledger path")
    parent = path.parent.lstat()
    if (
        not stat.S_ISDIR(parent.st_mode)
        or parent.st_uid != os.geteuid()
        or parent.st_mode & 0o077
    ):
        raise ValueError("use a private ledger directory (0700)")
    return path.parent.resolve(strict=True) / path.name


@contextmanager
def _open_lock(directory: Path) -> Iterator[None]:
    """Serialize first open across processes, including exclusive file creation."""
    import fcntl

    descriptor = os.open(directory, os.O_RDONLY)
    try:
        deadline = time.monotonic() + 5
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise ValueError("ledger directory busy") from None
                time.sleep(0.01)
        yield
    finally:
        os.close(descriptor)


_DDL = (
    """CREATE TABLE metadata (singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        tenant TEXT NOT NULL, floor_ms INTEGER NOT NULL CHECK(floor_ms BETWEEN
        0 AND 253402300800000), capacity INTEGER NOT NULL
        CHECK(capacity BETWEEN 1 AND 100000))""",
    """CREATE TABLE events (producer TEXT NOT NULL, event_id TEXT NOT NULL,
        timestamp_ms INTEGER NOT NULL CHECK(timestamp_ms BETWEEN 0 AND 253402300799999),
        payload TEXT NOT NULL, PRIMARY KEY(producer, event_id))""",
    "CREATE INDEX window_idx ON events(timestamp_ms, producer, event_id)",
)


def _initialize(db: sqlite3.Connection, tenant: str, capacity: int) -> None:
    db.execute(_DDL[0])
    db.execute("INSERT INTO metadata VALUES(1, ?, 0, ?)", (tenant, capacity))
    db.execute(_DDL[1])
    db.execute(_DDL[2])
    db.execute("PRAGMA user_version=1")


class Ledger:
    """Thread-safe tenant ledger. The initial capacity permanently caps row count.

    Each operation owns its connection. SQLite serializes writes (5 s lock
    timeout). Invalid data and unavailable storage raise ValueError.
    """

    def __init__(self, path: Path, tenant: str, *, capacity: int = _MAX_ROWS) -> None:
        _identifier(tenant)
        _integer(capacity, _MAX_ROWS)
        if not capacity:
            raise ValueError("capacity must be positive")
        self._tenant = tenant
        self._capacity = capacity
        try:
            self._path = _private_path(path)
            with _open_lock(self._path.parent):
                try:
                    os.close(
                        os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                    )
                    created = True
                except FileExistsError:
                    created = False
                with self._transaction(initialize=created):
                    pass
        except OSError as exc:
            raise ValueError("cannot open private ledger") from exc

    @property
    def tenant(self) -> str:
        """The single tenant authorized for this handle."""
        return self._tenant

    @property
    def floor_ms(self) -> int:
        """Oldest admissible event timestamp after confirmed retention."""
        with self._transaction() as (_, floor, _limit):
            return floor

    @contextmanager
    def _transaction(
        self, *, write: bool = False, initialize: bool = False
    ) -> Iterator[Tuple[sqlite3.Connection, int, int]]:
        try:
            info = _private_path(self._path).lstat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or info.st_nlink != 1
                or (not initialize and info.st_size == 0)
                or stat.S_IMODE(info.st_mode) != 0o600
            ):
                raise ValueError("use an owner-only regular ledger file (0600)")
            uri = self._path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db, db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE" if write or initialize else "BEGIN")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if initialize and not info.st_size and version == 0:
                    _initialize(db, self.tenant, self._capacity)
                elif version != 1:
                    raise ValueError("unsupported ledger version")
                schema(db, *_DDL, version=1)
                row = db.execute(
                    "SELECT tenant, floor_ms, capacity FROM metadata WHERE singleton=1"
                ).fetchone()
                if not row or row[0] != self.tenant:
                    raise ValueError("ledger tenant mismatch")
                yield db, row[1], min(row[2], self._capacity)
        except (OSError, sqlite3.Error) as exc:
            raise ValueError("ledger storage unavailable") from exc

    def append(self, events: Iterable[Event]) -> int:
        """Insert 1..1000 events atomically. Exact replays add zero rows."""
        batch: List[Tuple[str, str, int, str]] = []
        for event in events:
            if len(batch) >= _MAX_BATCH:
                raise ValueError("ledger batch too large")
            if type(event) is not Event or event.tenant != self.tenant:
                raise ValueError("expected tenant event")
            data = event.to_dict()
            validated = Event.from_dict(data)
            batch.append(
                (
                    validated.producer,
                    validated.event_id,
                    validated.timestamp_ms,
                    json.dumps(data, sort_keys=True),
                )
            )
        if not batch:
            raise ValueError("empty ledger batch")
        with self._transaction(write=True) as (db, floor, limit):
            if any(row[2] < floor for row in batch):
                raise ValueError("event predates retention floor")
            added = 0
            for row in batch:
                existing = db.execute(
                    "SELECT payload FROM events WHERE producer=? AND event_id=?",
                    row[:2],
                ).fetchone()
                if existing is None:
                    db.execute("INSERT INTO events VALUES(?, ?, ?, ?)", row)
                    added += 1
                elif existing[0] != row[3]:
                    raise ValueError("conflicting event replay")
            if (
                added
                and db.execute("SELECT count(*) FROM events").fetchone()[0] > limit
            ):
                raise ValueError("ledger capacity exceeded")
            return added

    def read(self, start_ms: int = 0, end_ms: int = _END_MS) -> List[Event]:
        """Read [start, end) ordered by timestamp, producer and event ID."""
        _integer(start_ms, _END_MS)
        _integer(end_ms, _END_MS)
        if start_ms > end_ms:
            raise ValueError("invalid ledger window")
        with self._transaction() as (db, _, _limit):
            rows = db.execute(
                "SELECT payload FROM events "
                "WHERE timestamp_ms >= ? AND timestamp_ms < ? "
                "ORDER BY timestamp_ms, producer, event_id",
                (start_ms, end_ms),
            ).fetchall()
        events = [Event.from_dict(json.loads(row[0])) for row in rows]
        if any(event.tenant != self.tenant for event in events):
            raise ValueError("ledger tenant mismatch")
        return events

    def prune(self, before_ms: int, *, confirm: bool = False) -> int:
        """Preview count. Confirm to delete and advance the replay floor."""
        _integer(before_ms, _END_MS)
        if type(confirm) is not bool:
            raise ValueError("expected boolean confirmation")
        with self._transaction(write=confirm) as (db, floor, _limit):
            if before_ms <= floor:
                return 0
            if not confirm:
                return int(
                    db.execute(
                        "SELECT count(*) FROM events WHERE timestamp_ms < ?",
                        (before_ms,),
                    ).fetchone()[0]
                )
            db.execute("UPDATE metadata SET floor_ms=? WHERE singleton=1", (before_ms,))
            return db.execute(
                "DELETE FROM events WHERE timestamp_ms < ?", (before_ms,)
            ).rowcount

    def backup(self, path: Path) -> None:
        """Publish a complete private snapshot atomically, never replacing a file."""
        with self._transaction() as (db, _, _limit):
            target = _private_path(path)
            with TemporaryDirectory(dir=target.parent) as folder:
                snapshot = Path(folder) / "snapshot"
                snapshot.touch(mode=0o600, exist_ok=False)
                with closing(sqlite3.connect(snapshot)) as copy:
                    db.backup(copy)
                os.link(snapshot, target)
