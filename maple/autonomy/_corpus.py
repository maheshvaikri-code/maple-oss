# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private scoped retrieval on stable, trusted local POSIX storage."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional, Tuple

from maple._sqlite_schema import schema
from maple.observe.ledger import _open_lock, _private_path

_DDL = (
    """CREATE TABLE metadata (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        tenant TEXT NOT NULL, workspace TEXT NOT NULL,
        watermark INTEGER NOT NULL CHECK(watermark>=0),
        digest TEXT NOT NULL CHECK(length(digest)=64))""",
    """CREATE TABLE documents (
        key TEXT NOT NULL PRIMARY KEY CHECK(length(key) BETWEEN 1 AND 64),
        revision INTEGER NOT NULL CHECK(revision>0),
        text TEXT NOT NULL CHECK(length(CAST(text AS BLOB))<=8192),
        readers TEXT NOT NULL CHECK(length(readers)<=2079),
        expires_ms INTEGER NOT NULL CHECK(expires_ms>=0),
        CHECK((expires_ms=0 AND text='' AND readers='') OR
              (expires_ms>0 AND text<>'' AND readers<>'')))""",
)


def _identifier(value: str) -> None:
    if type(value) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError("invalid identifier")


def _number(value: int) -> None:
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("invalid revision or time")


class _Row(NamedTuple):
    revision: int
    text: str = ""
    readers: str = ""
    expires_ms: int = 0


_Rows = Dict[str, _Row]


def _live(row: _Row, now_ms: int) -> None:
    if (
        type(row.text) is not str
        or len(row.text) > 8192
        or not row.text.strip()
        or re.search(r"[\ud800-\udfff]", row.text)
        or len(row.text.encode()) > 8192
        or type(row.readers) is not str
        or len(row.readers) > 2079
        or row.expires_ms <= now_ms
    ):
        raise ValueError("invalid document")
    readers = row.readers.split(",")
    if len(readers) > 32 or len(set(readers)) != len(readers):
        raise ValueError("invalid readers")
    for reader in readers:
        _identifier(reader)


class Corpus:
    """Thread-safe, one file per scope. The host supplies trusted time and identity.

    Use an independent current digest when opening a restored file. Never swap
    files under live handles. Digests detect damage, not malicious writers.
    """

    def __init__(
        self,
        path: Path,
        tenant: str,
        workspace: str,
        *,
        create: bool = False,
        expected: Optional[str] = None,
    ) -> None:
        _identifier(tenant)
        _identifier(workspace)
        if type(create) is not bool or (
            expected is not None
            and (
                create
                or type(expected) is not str
                or not re.fullmatch("[a-f0-9]{64}", expected)
            )
        ):
            raise ValueError("invalid checkpoint")
        self._scope = (tenant, workspace)
        try:
            self._path = _private_path(path)
            with _open_lock(self._path.parent):
                if create:
                    os.close(
                        os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                    )
                self._identity = self._check_file()
                with self._transaction(create=create) as (_, digest):
                    if expected is not None and expected != digest:
                        raise ValueError("checkpoint mismatch")
        except (OSError, UnicodeError) as exc:
            raise ValueError("cannot open corpus") from exc

    def _check_file(self) -> Tuple[int, int]:
        info = _private_path(self._path).lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
        ):
            raise ValueError("invalid corpus file")
        return info.st_dev, info.st_ino

    def _digest(self, watermark: int, rows: _Rows) -> str:
        state = (self._scope, watermark, sorted(rows.items()))
        return sha256(json.dumps(state, ensure_ascii=False).encode()).hexdigest()

    def _load(self, db: sqlite3.Connection) -> Tuple[int, _Rows, str]:
        meta = db.execute(
            "SELECT singleton,tenant,workspace,watermark,digest FROM metadata LIMIT 2"
        ).fetchall()
        if len(meta) != 1 or meta[0][:3] != (1, *self._scope):
            raise ValueError("invalid corpus scope")
        watermark, digest = meta[0][3:]
        _number(watermark)
        rows: _Rows = {}
        for key, rev, text, readers, expiry in db.execute(
            "SELECT key,revision,text,readers,expires_ms FROM documents LIMIT 257"
        ):
            _identifier(key)
            _number(rev)
            _number(expiry)
            if not rev or key in rows or len(rows) >= 256:
                raise ValueError("invalid corpus record")
            row = _Row(rev, text, readers, expiry)
            if row != _Row(rev):
                _live(row, watermark)
            rows[key] = row
        if digest != self._digest(watermark, rows):
            raise ValueError("corpus integrity mismatch")
        return watermark, rows, digest

    @contextmanager
    def _transaction(
        self, now_ms: Optional[int] = None, *, create: bool = False
    ) -> Iterator[Tuple[_Rows, str]]:
        try:
            if self._check_file() != self._identity:
                raise ValueError("corpus file replaced")
            uri = self._path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db, db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("PRAGMA secure_delete=ON")
                db.execute("BEGIN IMMEDIATE")
                if create:
                    db.execute("PRAGMA user_version=1")
                if schema(db, *_DDL, create=create, version=1):
                    db.execute(
                        "INSERT INTO metadata VALUES(1,?,?,0,?)",
                        (*self._scope, self._digest(0, {})),
                    )
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='trigger'"
                ).fetchone():
                    raise ValueError("unexpected corpus trigger")
                # The state digest covers rows, but replacement also depends
                # on SQLite finding the live row through its unique index.
                if db.execute("PRAGMA integrity_check(1)").fetchall() != [("ok",)]:
                    raise ValueError("corpus integrity mismatch")
                watermark, original, digest = self._load(db)
                if now_ms is None:
                    yield original, digest
                    return
                if now_ms < watermark:
                    raise ValueError("clock regression")
                rows = {
                    key: row if row.expires_ms > now_ms else _Row(row.revision)
                    for key, row in original.items()
                }
                yield rows, digest
                db.executemany(
                    "INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?)",
                    (
                        (key, *row)
                        for key, row in rows.items()
                        if original.get(key) != row
                    ),
                )
                db.execute(
                    "UPDATE metadata SET watermark=?, digest=? WHERE singleton=1",
                    (now_ms, self._digest(now_ms, rows)),
                )
        except (OSError, sqlite3.Error, UnicodeError) as exc:
            raise ValueError("corpus storage unavailable") from exc

    def digest(self) -> str:
        with self._transaction() as (_, digest):
            return digest

    def put(
        self,
        key: str,
        text: str,
        readers: Tuple[str, ...],
        expires_ms: int,
        revision: int,
        now_ms: int,
    ) -> None:
        _identifier(key)
        _number(now_ms)
        _number(revision)
        _number(expires_ms)
        if not revision or type(readers) is not tuple or not 1 <= len(readers) <= 32:
            raise ValueError("invalid document")
        for actor in readers:
            _identifier(actor)
        row = _Row(revision, text, ",".join(readers), expires_ms)
        _live(row, now_ms)
        with self._transaction(now_ms) as (rows, _):
            old = rows.get(key)
            if old is None:
                if len(rows) >= 256:
                    raise ValueError("corpus full")
            elif not old.expires_ms or revision <= old.revision:
                raise ValueError("revision conflict")
            rows[key] = row

    def delete(self, key: str, revision: int, now_ms: int) -> None:
        _identifier(key)
        _number(now_ms)
        _number(revision)
        with self._transaction(now_ms) as (rows, _):
            old = rows.get(key)
            if not old or not old.expires_ms or revision <= old.revision:
                raise ValueError("revision conflict")
            rows[key] = _Row(revision)

    def sweep(self, now_ms: int) -> None:
        _number(now_ms)
        with self._transaction(now_ms):
            pass

    def visible(self, actor: str, now_ms: int) -> List[Tuple[str, str]]:
        _identifier(actor)
        _number(now_ms)
        with self._transaction(now_ms) as (rows, _):
            return [
                (key, row.text)
                for key, row in sorted(rows.items())
                if actor in row.readers.split(",")
            ]
