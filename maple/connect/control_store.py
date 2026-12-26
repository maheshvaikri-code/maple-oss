# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Host storage. Faults raise control_unavailable. Never retry unknown commits."""

import json
import math
import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple, TypeVar, Union

from maple._sqlite_schema import schema

from .contract import ConnectError

__all__ = ["SQLiteControlStore", "PostgresControlStore"]
_Doc = Dict[str, Any]
_T = TypeVar("_T")
_MAX_BYTES = 1 << 20
_MAX_ROWS = 1024


def _unique(pairs: List[Tuple[str, Any]]) -> _Doc:
    doc = dict(pairs)
    if len(doc) != len(pairs):
        raise ValueError
    return doc


def _validate(value: Any, depth: int = 0) -> None:
    if depth > 32:
        raise ValueError
    if type(value) is dict:
        for k, v in value.items():
            if type(k) is not str:
                raise ValueError
            k.encode()
            _validate(v, depth + 1)
    elif type(value) is list:
        for item in value:
            _validate(item, depth + 1)
    elif type(value) is str:
        value.encode()
    elif type(value) is float:
        if not math.isfinite(value):
            raise ValueError
    elif value is not None and type(value) not in (bool, int):
        raise ValueError


def _check(doc: _Doc, tenant: str, name: str) -> _Doc:
    if (
        type(doc) is not dict
        or doc.get("tenant", tenant) != tenant
        or doc.get("operation", name) != name
    ):
        raise ValueError
    _validate(doc)
    return doc


def _decode(raw: str, tenant: str, name: str) -> _Doc:
    if type(raw) is not str or len(raw.encode()) > _MAX_BYTES:
        raise ValueError
    return _check(json.loads(raw, object_pairs_hook=_unique), tenant, name)


class _Rejected(Exception):
    """Distinguish a trusted policy rejection from errors raised by a driver."""


class _Store:
    _postgres = False

    def __init__(self, connect: Callable[[], Any]):
        self._connect = connect

    def _sql(self, query: str) -> str:
        return query.replace("?", "%s") if self._postgres else query

    def _begin(self, db: Any, cursor: Any, writer: Optional[str]) -> None:
        if not self._postgres:
            cursor.execute("BEGIN IMMEDIATE" if writer is not None else "BEGIN")
            return
        if db.autocommit:
            raise ValueError
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cursor.execute("SET LOCAL lock_timeout = '5s'")
        cursor.execute("SET LOCAL statement_timeout = '10s'")
        cursor.execute(
            "SELECT pg_is_in_recovery() OR "
            "current_setting('transaction_read_only')='on'"
        )
        if cursor.fetchone()[0] is not False:
            raise ValueError
        if writer is not None:
            # Serialize creation and the tenant-wide row limit. READ COMMITTED
            # gives the next statement a fresh snapshot after waiting.
            cursor.execute("SELECT pg_advisory_xact_lock(210, hashtext(%s))", (writer,))

    @contextmanager
    def _transaction(self, writer: Optional[str] = None) -> Iterator[Any]:
        try:
            with closing(self._connect()) as db:
                try:
                    with closing(db.cursor()) as cursor:
                        self._begin(db, cursor, writer)
                        yield cursor
                    db.commit()
                except BaseException:
                    db.rollback()
                    raise
        except _Rejected as exc:
            code = exc.args[0]
        except Exception:
            code = "control_unavailable"
        else:
            return
        # Raise outside the handler to discard even __context__ from drivers.
        raise ConnectError(code)

    def initialize(self) -> None:
        """Create the isolated table once before starting workers. Safe to repeat."""
        self._initialize_table(journal=False)

    def _initialize_table(self, *, journal: bool) -> None:
        text = 'TEXT COLLATE "C"' if self._postgres else "TEXT"
        size = (
            "octet_length(document)"
            if self._postgres
            else "length(CAST(document AS BLOB))"
        )
        controls = f"""CREATE TABLE IF NOT EXISTS maple_connect_controls (
                tenant {text} NOT NULL, name {text} NOT NULL,
                document TEXT NOT NULL CHECK ({size} <= {_MAX_BYTES}),
                PRIMARY KEY (tenant,name))"""
        events = f"""CREATE TABLE IF NOT EXISTS maple_connect_journal (
                tenant {text} NOT NULL, id BIGINT NOT NULL CHECK (id > 0),
                region {text} NOT NULL, operation {text} NOT NULL,
                actor {text} NOT NULL, request_id {text} NOT NULL,
                event {text} NOT NULL, recorded DOUBLE PRECISION NOT NULL,
                phase INTEGER NOT NULL, price BIGINT,
                PRIMARY KEY (tenant, id),
                UNIQUE (tenant, request_id, phase),
                CHECK ((phase=0 AND event='start' AND price IS NOT NULL AND price>=0)
                    OR (phase=1 AND event IN ('success','denied','failed','invalid')
                        AND price IS NULL)))"""
        target, companion = (events, controls) if journal else (controls, events)
        with self._transaction() as cur:
            if self._postgres:
                cur.execute(target)
            else:
                schema(cur.connection, target, create=True, companion=companion)

    def _read(self, cur: Any, tenant: str, name: str) -> Optional[_Doc]:
        cur.execute(
            self._sql(
                "SELECT document FROM maple_connect_controls WHERE tenant=? AND name=?"
            ),
            (tenant, name),
        )
        row = cur.fetchone()
        return None if row is None else _decode(row[0], tenant, name)

    def read(self, tenant: str, name: str) -> Optional[_Doc]:
        """Read one detached document or None for absence."""
        with self._transaction() as cur:
            return self._read(cur, tenant, name)

    def rows(self, tenant: str) -> List[_Doc]:
        """Read a detached tenant snapshot in operation order."""
        return self.snapshot(tenant)[0]

    def _now(self, cur: Any) -> float:
        cur.execute(
            "SELECT EXTRACT(EPOCH FROM clock_timestamp())"
            if self._postgres
            else "SELECT (julianday('now') - 2440587.5) * 86400"
        )
        now = float(cur.fetchone()[0])
        if not math.isfinite(now):
            raise ValueError
        return now

    def snapshot(self, tenant: str) -> Tuple[List[_Doc], float]:
        """Return ordered documents and the authority's Unix time under one lock."""
        with self._transaction(tenant) as cur:
            cur.execute(
                self._sql(
                    "SELECT name,document FROM maple_connect_controls "
                    "WHERE tenant=? ORDER BY name LIMIT ?"
                ),
                (tenant, _MAX_ROWS + 1),
            )
            rows = cur.fetchall()
            if len(rows) > _MAX_ROWS:
                raise ValueError
            return [_decode(raw, tenant, name) for name, raw in rows], self._now(cur)

    def transact(
        self,
        tenant: str,
        name: str,
        callback: Callable[[Optional[_Doc], float], Tuple[Optional[_Doc], _T]],
    ) -> _T:
        """Apply a trusted, nonblocking callback once under the writer lock.

        Inputs are current document and database Unix seconds. Return replacement
        (None deletes) and result. Raise ConnectError with a safe code to abort.
        """
        if type(tenant) is not str or type(name) is not str:
            raise ConnectError("control_unavailable")
        with self._transaction(tenant) as cur:
            current = self._read(cur, tenant, name)
            now = self._now(cur)
            try:
                replacement, result = callback(current, now)
            except ConnectError as exc:
                raise _Rejected(exc.code) from None
            if replacement is None:
                cur.execute(
                    self._sql(
                        "DELETE FROM maple_connect_controls WHERE tenant=? AND name=?"
                    ),
                    (tenant, name),
                )
                return result
            raw = json.dumps(
                _check(replacement, tenant, name),
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
            if len(raw.encode()) > _MAX_BYTES:
                raise ValueError
            if current is None:
                cur.execute(
                    self._sql(
                        "SELECT count(*) FROM maple_connect_controls WHERE tenant=?"
                    ),
                    (tenant,),
                )
                if cur.fetchone()[0] >= _MAX_ROWS:
                    raise ValueError
                query = (
                    "INSERT INTO maple_connect_controls "
                    "(document,tenant,name) VALUES (?,?,?)"
                )
            else:
                query = (
                    "UPDATE maple_connect_controls SET document=? "
                    "WHERE tenant=? AND name=?"
                )
            cur.execute(self._sql(query), (raw, tenant, name))
            if cur.rowcount != 1:
                raise ValueError
            return result


class SQLiteControlStore(_Store):
    """Thread-safe local store. Use a dedicated private file on one host."""

    def __init__(self, path: Union[str, Path]):
        location = Path(path).absolute()

        def connect() -> sqlite3.Connection:
            # SQLite reopens by path. Host must keep the directory private.
            if os.name == "posix":
                # Closing any other descriptor on an existing database can
                # release this process's POSIX record locks held by SQLite.
                try:
                    info = location.lstat()
                except FileNotFoundError:
                    try:
                        fd = os.open(
                            location, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600
                        )
                    except FileExistsError:
                        info = location.lstat()
                    else:
                        os.close(fd)
                        info = location.lstat()
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077
                    or info.st_nlink != 1
                ):
                    raise ValueError
            return sqlite3.connect(location, timeout=5)

        super().__init__(connect)


class PostgresControlStore(_Store):
    """Thread-safe with a thread-safe factory returning fresh non-autocommit
    DB-API connections (%s parameters) to a fenced writer. Set host I/O timeouts.
    """

    _postgres = True
