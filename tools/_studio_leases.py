"""Local fencing and snapshot storage for trusted, disposable Studio trials."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path
from time import time_ns
from typing import Iterator

_LIMIT = 256 * 1024
_SECOND = 10**9
_MAX_INT = 2**63 - 1
_SCHEMA = (
    "CREATE TABLE ledger (id INTEGER PRIMARY KEY CHECK(id=1),"
    "clock INTEGER NOT NULL CHECK(clock>=0),"
    "owner TEXT NOT NULL,epoch INTEGER NOT NULL CHECK(epoch>=0),"
    "expires INTEGER NOT NULL CHECK(expires>=0),"
    "revision INTEGER NOT NULL CHECK(revision>=0),"
    f"snapshot BLOB CHECK(length(snapshot)<={_LIMIT}),"
    "CHECK((revision=0)=(snapshot IS NULL)),"
    "CHECK((epoch=0 AND owner='' AND expires=0 AND revision=0) OR "
    "(epoch>0 AND length(owner)=32 AND owner NOT GLOB '*[^a-f0-9]*' AND expires>0)))"
)


def _private(path: Path, directory: bool = False) -> os.stat_result:
    info = path.lstat()
    mode = stat.S_IFDIR | 0o700 if directory else stat.S_IFREG | 0o600
    if (
        info.st_uid != os.geteuid()
        or info.st_mode != mode
        or (not directory and info.st_nlink != 1)
    ):
        raise ValueError("Use a private 0700 directory and single-link 0600 ledger")
    return info


def _owner(owner: str) -> None:
    if type(owner) is not str or not re.fullmatch("[a-f0-9]{32}", owner):
        raise ValueError("Expected a fresh lowercase hex process identifier")


def _check(value: object, remaining: int, depth: int = 0) -> int:
    # Bound expansion of shared references before the encoder allocates output.
    if depth > 64 or remaining <= 0:
        raise ValueError("Snapshot exceeds size or nesting limit")
    remaining -= 1
    if type(value) is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("Snapshot keys must be strings")
            remaining = _check(item, remaining - len(key), depth + 1)
    elif type(value) is list:
        for item in value:
            remaining = _check(item, remaining, depth + 1)
    elif type(value) is str:
        remaining -= len(value)
    elif type(value) is int:
        remaining -= value.bit_length() // 4
    elif value is not None and type(value) is not bool:
        raise ValueError("Expected JSON with integer numbers")
    return remaining


def _encode(state: dict) -> bytes:
    if type(state) is not dict or _check(state, _LIMIT) < 0:
        raise ValueError("Expected a bounded snapshot object")
    data = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode()
    if len(data) > _LIMIT:
        raise ValueError("Snapshot exceeds 256 KiB")
    return data


def _decode(data: bytes) -> dict:
    if type(data) is not bytes or len(data) > _LIMIT:
        raise ValueError("Invalid stored snapshot")
    try:
        state = json.loads(data.decode())
    except RecursionError as exc:
        raise ValueError("Invalid snapshot depth") from exc
    # Only accept the encoder's exact representation, including unique keys.
    if not isinstance(state, dict) or _encode(state) != data:
        raise ValueError("Invalid stored snapshot")
    return state


class Busy(RuntimeError):
    """A different controller currently holds the lease."""


class Ledger:
    """Thread-safe through separate SQLite transactions on one trusted local disk."""

    def __init__(self, path: Path) -> None:
        if (
            os.name != "posix"
            or not isinstance(path, Path)
            or ".." in path.parts
            or path.name.lower().endswith(("-journal", "-wal", "-shm"))
        ):
            raise ValueError("Expected a private local POSIX path")
        self._path = path.absolute()
        try:
            _private(self._path.parent, directory=True)
            try:
                os.close(
                    os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                )
            except FileExistsError:
                pass
            self._file = _private(self._path)
        except OSError as exc:
            raise ValueError("Cannot open private ledger") from exc
        with self._transaction(initialize=True):
            pass

    @contextmanager
    def _transaction(
        self, *, initialize: bool = False
    ) -> Iterator[tuple[sqlite3.Connection, sqlite3.Row, int, dict | None]]:
        try:
            _private(self._path.parent, directory=True)
            if not os.path.samestat(self._file, _private(self._path)):
                raise ValueError("Ledger file changed")
            for suffix in ("-journal", "-wal", "-shm"):
                try:
                    _private(Path(str(self._path) + suffix))
                except FileNotFoundError:
                    continue
            with closing(
                sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True)
            ) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("BEGIN IMMEDIATE")
                schema = [
                    r[0] for r in db.execute("SELECT sql FROM sqlite_master LIMIT 2")
                ]
                if not schema and initialize and not self._file.st_size:
                    db.execute(_SCHEMA)
                    db.execute("INSERT INTO ledger VALUES(1,0,'',0,0,0,NULL)")
                elif schema != [_SCHEMA]:
                    raise ValueError("Unexpected ledger schema")
                row = db.execute(
                    "SELECT clock,owner,epoch,expires,revision, "
                    "CASE WHEN length(snapshot)<=? THEN snapshot END AS snapshot "
                    "FROM ledger WHERE id=1",
                    (_LIMIT,),
                ).fetchone()
                if row is None or any(
                    type(row[k]) is not int or row[k] < 0
                    for k in ("clock", "epoch", "expires", "revision")
                ):
                    raise ValueError("Invalid ledger counters")
                snapshot = _decode(row["snapshot"]) if row["revision"] else None
                now = time_ns()
                if now < row["clock"]:
                    raise RuntimeError("Ledger clock moved backwards")
                db.execute("UPDATE ledger SET clock=? WHERE id=1", (now,))
                yield db, row, now, snapshot
        except OSError as exc:
            raise ValueError("Cannot access private ledger") from exc
        except sqlite3.Error as exc:
            raise RuntimeError("Ledger unavailable") from exc

    def acquire(self, owner: str, ttl: int) -> int:
        """Renew live ownership or issue a new epoch for 1–60 seconds."""
        _owner(owner)
        if type(ttl) is not int or not 1 <= ttl <= 60:
            raise ValueError("TTL must be 1–60 seconds")
        with self._transaction() as (db, row, now, _):
            expired = now >= row["expires"]
            if expired or owner == row["owner"]:
                epoch: int = row["epoch"] + int(expired)
                if epoch > _MAX_INT:
                    raise RuntimeError("Epoch exhausted")
                db.execute(
                    "UPDATE ledger SET owner=?,epoch=?,expires=? WHERE id=1",
                    (owner, epoch, now + ttl * _SECOND),
                )
                return epoch
        raise Busy("Ledger busy")

    def read(self) -> tuple[int, dict | None]:
        """Return the committed revision and a detached snapshot."""
        with self._transaction() as (_, row, _now, snapshot):
            return row["revision"], snapshot

    def authorize(self, owner: str, epoch: int, revision: int) -> None:
        """Check a queued launch again after it gets a worker thread."""
        _owner(owner)
        with self._transaction() as (_, row, now, _):
            if (
                type(epoch) is not int
                or type(revision) is not int
                or now >= row["expires"]
                or (owner, epoch, revision)
                != (row["owner"], row["epoch"], row["revision"])
            ):
                raise RuntimeError("Expired lease, stale epoch or stale revision")

    def write(self, owner: str, epoch: int, revision: int, state: dict) -> int:
        """Advance one revision only for a live lease and current snapshot."""
        _owner(owner)
        if (
            type(epoch) is not int
            or not 1 <= epoch <= _MAX_INT
            or type(revision) is not int
            or not 0 <= revision < _MAX_INT
        ):
            raise ValueError("Invalid epoch or revision")
        data = _encode(state)
        with self._transaction() as (db, row, now, _):
            if now < row["expires"] and (owner, epoch, revision) == (
                row["owner"],
                row["epoch"],
                row["revision"],
            ):
                db.execute(
                    "UPDATE ledger SET revision=?,snapshot=? WHERE id=1",
                    (revision + 1, data),
                )
                return revision + 1
        raise RuntimeError("Expired lease, stale epoch or stale revision")
