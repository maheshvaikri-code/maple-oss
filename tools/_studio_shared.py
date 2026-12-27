"""Authenticated, bounded Studio directory images in PostgreSQL (ADR 233)."""

from __future__ import annotations

import hmac
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, Iterator, Protocol, cast

from maple._http_contract import decode_object
from maple.durable.db import Database, DurableError
from tools._studio_directory import (
    _SCHEMA,
    Conflict,
    Directory,
    DirectoryUnavailable,
    _audit,
    _folded,
    _text,
)

_BACKUP = b"MAPLE-STUDIO-1\n"
_LIMIT = 16 * 1024 * 1024
_TABLE = """
CREATE TABLE IF NOT EXISTS public.maple_studio_directory_v1 (
    tenant text PRIMARY KEY,
    image bytea NOT NULL CHECK (octet_length(image) BETWEEN 1 AND 16777216),
    tag bytea NOT NULL CHECK (octet_length(tag) = 32)
)
"""


class _Image(Protocol):
    """Python 3.11+ SQLite methods, also checked at startup."""

    def serialize(self) -> bytes: ...
    def deserialize(self, data: bytes) -> None: ...


def _private(path: Path, *, write: bool = False) -> int:
    parent = path.parent.lstat()
    if parent.st_mode != stat.S_IFDIR | 0o700 or parent.st_uid != os.geteuid():
        raise ValueError("Use a private directory (0700)")
    mode = os.O_WRONLY | os.O_CREAT | os.O_EXCL if write else os.O_RDONLY
    fd = os.open(path, mode | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if (
        info.st_mode != stat.S_IFREG | 0o600
        or info.st_uid != os.geteuid()
        or info.st_nlink != 1
    ):
        os.close(fd)
        raise ValueError("Use a private file (0600)")
    return fd


def _read(path: Path, limit: int) -> bytes:
    try:
        with os.fdopen(_private(path), "rb") as stream:
            raw = stream.read(limit + 1)
    except OSError:
        raise ValueError("Cannot read private Studio file") from None
    if not 0 < len(raw) <= limit:
        raise ValueError("Invalid Studio file size")
    return raw


def _configuration(path: Path) -> tuple[Database, bytes]:
    data = decode_object(_read(path, 16384), max_depth=1)
    key = data.pop("key", None)
    if (
        not isinstance(key, str)
        or not re.fullmatch("[0-9a-f]{64}", key)
        or set(data)
        not in (
            {"user", "database", "unix_sock"},
            {"user", "database", "host", "port", "ca", "password"},
        )
        or any(
            not isinstance(value, str) or not value or "\0" in value
            for name, value in data.items()
            if name != "port"
        )
        or type(data.get("port", 5432)) is not int
    ):
        raise ValueError("Invalid shared directory configuration")
    return Database(**data), bytes.fromhex(key)


def _reset(db: sqlite3.Connection) -> None:
    db.execute("UPDATE sessions SET closed=1 WHERE closed=0")
    db.execute("UPDATE users SET operator=NULL,role=NULL")
    db.execute("DELETE FROM approvals")
    db.execute("UPDATE state SET version=version+1")
    _audit(db, "recovery", "restore", "directory")


class SharedDirectory(Directory):
    """Thread-safe. PostgreSQL serializes writers for the lifetime of each edit."""

    shared = True

    def __init__(
        self,
        path: Path,
        tenant: str,
        *,
        create: bool = False,
        _recovery: tuple[Path, str] | None = None,
    ) -> None:
        if os.name != "posix" or not all(
            hasattr(sqlite3.Connection, name) for name in ("serialize", "deserialize")
        ):
            raise ValueError("Shared Studio requires POSIX and SQLite serialization")
        self.path = path.absolute()
        self.tenant = _text(tenant)
        self._database, self._key = _configuration(self.path)
        if _recovery is None:
            with self._transaction(create=create):
                pass
        else:
            image = self._backup(*_recovery)
            with self._transaction(create=True, recovery=image) as (db, _):
                _reset(db)

    def _tag(self, purpose: bytes, image: bytes) -> bytes:
        mac = hmac.new(self._key, purpose + self.tenant.encode() + b"\0", "sha256")
        mac.update(image)
        return mac.digest()

    @contextmanager
    def _locked(self, create: bool, write: bool) -> Iterator[tuple[Any, bytes]]:
        try:
            if _configuration(self.path) != (self._database, self._key):
                raise DirectoryUnavailable("Shared directory configuration changed")
            with self._database._transaction() as cur:
                if create:
                    cur.execute(_TABLE)
                    yield cur, b""
                    return
                cur.execute(
                    (
                        "SELECT image,tag FROM public.maple_studio_directory_v1 "
                        "WHERE tenant=%s AND octet_length(image) BETWEEN 1 AND %s "
                        "AND octet_length(tag)=32 FOR UPDATE"
                        if write
                        else "SELECT image,tag FROM public.maple_studio_directory_v1 "
                        "WHERE tenant=%s AND octet_length(image) BETWEEN 1 AND %s "
                        "AND octet_length(tag)=32 FOR SHARE"
                    ),
                    (self.tenant, _LIMIT),
                )
                row = cur.fetchone()
                if not row or not hmac.compare_digest(
                    row[1], self._tag(b"state:", row[0])
                ):
                    raise DirectoryUnavailable("Missing or unauthenticated directory")
                yield cur, row[0]
        except DurableError:
            raise DirectoryUnavailable("Shared directory unavailable") from None

    @contextmanager
    def _transaction(
        self, *, write: bool = False, create: bool = False, recovery: bytes = b""
    ) -> Iterator[tuple[sqlite3.Connection, int]]:
        try:
            with self._locked(create, write) as (cur, current), closing(
                sqlite3.connect(":memory:")
            ) as db:
                db.row_factory = sqlite3.Row
                db.create_collation("folded", _folded)
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA temp_store=MEMORY")
                if create and not recovery:
                    db.executescript(_SCHEMA)
                    db.execute("INSERT INTO state VALUES (?,0)", (self.tenant,))
                else:
                    cast(_Image, db).deserialize(recovery or current)
                    db.execute("BEGIN")
                # Deserialization replaces the pager and resets secure_delete.
                db.execute("PRAGMA secure_delete=ON")
                state = db.execute("SELECT tenant,version FROM state").fetchall()
                if (
                    len(state) != 1
                    or state[0][0] != self.tenant
                    or type(state[0][1]) is not int
                ):
                    raise ValueError("Invalid directory state")
                yield db, state[0][1]
                if create or write:
                    db.commit()
                    image = cast(_Image, db).serialize()
                    if len(image) > _LIMIT:
                        raise DirectoryUnavailable("Shared directory capacity exceeded")
                    cur.execute(
                        (
                            "INSERT INTO public.maple_studio_directory_v1 "
                            "(image,tag,tenant) "
                            "VALUES (%s,%s,%s)"
                            if create
                            else "UPDATE public.maple_studio_directory_v1 "
                            "SET image=%s,tag=%s WHERE tenant=%s"
                        ),
                        (image, self._tag(b"state:", image), self.tenant),
                    )
                    if cur.rowcount != 1:
                        raise ValueError("Directory write failed")
        except sqlite3.IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise Conflict("Name or workspace already reserved") from exc
            raise ValueError("Invalid directory reference or access") from exc
        except sqlite3.Error:
            raise ValueError("Invalid shared directory image") from None

    def checkpoint(self) -> str:
        """Keep this witness independently of the database and the backup."""
        with self._locked(False, False) as (_, image):
            return self._tag(b"witness:", image).hex()

    def verify_checkpoint(self, token: str) -> None:
        if not hmac.compare_digest(self.checkpoint().encode(), token.encode()):
            raise ValueError("Directory checkpoint mismatch")

    def export_backup(self, path: Path) -> str:
        with self._locked(False, False) as (_, image):
            token = self._tag(b"witness:", image).hex()
        try:
            with os.fdopen(_private(path, write=True), "wb") as stream:
                stream.write(_BACKUP)
                stream.write(image)
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            raise ValueError("Cannot create private backup") from None
        return token

    def _backup(self, path: Path, token: str) -> bytes:
        raw = _read(path, _LIMIT + len(_BACKUP))
        if not raw.startswith(_BACKUP):
            raise ValueError("Missing Studio backup header")
        image = raw[len(_BACKUP) :]
        if not hmac.compare_digest(
            self._tag(b"witness:", image).hex().encode(), token.encode()
        ):
            raise ValueError("Backup checkpoint mismatch")
        return image

    def restore_backup(self, path: Path, token: str) -> None:
        """Reconcile only a current, authenticated backup under the row lock."""
        image = self._backup(path, token)
        with self._transaction(write=True) as (db, _):
            if not hmac.compare_digest(image, cast(_Image, db).serialize()):
                raise Conflict("Backup no longer current")
            _reset(db)

    @classmethod
    def recover(
        cls, config: Path, tenant: str, backup: Path, token: str
    ) -> SharedDirectory:
        """Create an empty destination from the latest independently witnessed image."""
        return cls(config, tenant, _recovery=(backup, token))
