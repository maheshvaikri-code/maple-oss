# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Local audit journal and explicit per-tenant environment bindings."""

import os
import re
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from typing import Dict, List, Mapping, Tuple, Union

from maple._sqlite_schema import schema

from .contract import ConnectError


class EnvironmentSecrets:
    """Resolve only configured (tenant, alias) pairs, reading afresh each call."""

    def __init__(self, bindings: Mapping[Tuple[str, str], str]):
        self._bindings = dict(bindings)
        for key, name in self._bindings.items():
            if (
                type(key) is not tuple
                or len(key) != 2
                or any(type(part) is not str or not part for part in key)
                or type(name) is not str
                or not re.fullmatch("[A-Z_][A-Z0-9_]{0,127}", name)
            ):
                raise ConnectError("invalid")

    def __call__(self, tenant: str, alias: str) -> str:
        name = self._bindings.get((tenant, alias))
        value = os.environ.get(name) if name else None
        if not value:
            raise ConnectError("failed")
        return value


_SCHEMA = """
CREATE TABLE connect_events (
    seq INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    tenant TEXT NOT NULL, actor TEXT NOT NULL, operation TEXT NOT NULL,
    event TEXT NOT NULL CHECK(event IN ('start','success','invalid','denied','failed')),
    request_id TEXT NOT NULL,
    terminal INTEGER NOT NULL CHECK(terminal = (event != 'start')),
    UNIQUE(request_id, terminal)
)
"""


_INDEX = "CREATE INDEX tenant_events ON connect_events(tenant,seq)"


class SQLiteAudit:
    """Host-only journal. Use a dedicated file in a trusted private directory."""

    def __init__(self, path: Union[str, Path]):
        self._path = Path(path).absolute()
        try:
            fd = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if (
                db.execute("PRAGMA user_version").fetchone() == (0,)
                and db.execute("PRAGMA application_id").fetchone() == (0,)
                and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
            ):
                db.execute(_SCHEMA)
                db.execute(_INDEX)
                db.execute("PRAGMA application_id=0x4d504c43")
                db.execute("PRAGMA user_version=1")
            self._check_version(db)
            try:
                schema(db, _SCHEMA, _INDEX, version=1, application=0x4D504C43)
            except ValueError:
                raise ConnectError("audit_unavailable") from None

    @staticmethod
    def _check_version(db: sqlite3.Connection) -> None:
        if db.execute("PRAGMA application_id").fetchone() != (
            0x4D504C43,
        ) or db.execute("PRAGMA user_version").fetchone() != (1,):
            raise ConnectError("audit_unavailable")

    def _open(self) -> sqlite3.Connection:
        db = self._connect()
        try:
            self._check_version(db)
        except Exception:
            db.close()
            raise
        return db

    def _connect(self) -> sqlite3.Connection:
        info = self._path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or (os.name == "posix" and info.st_mode & 0o077)
        ):
            raise ConnectError("audit_unavailable")
        # Missing journals must not silently reappear halfway through a call.
        return sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True, timeout=3)

    def __call__(
        self, tenant: str, actor: str, name: str, event: str, request_id: str
    ) -> None:
        """Persist a start or one matching terminal event in a short transaction."""
        with closing(self._open()) as db, db:
            if (
                event != "start"
                and not db.execute(
                    "SELECT 1 FROM connect_events WHERE request_id=? AND terminal=0 "
                    "AND tenant=? AND actor=? AND operation=?",
                    (request_id, tenant, actor, name),
                ).fetchone()
            ):
                raise ConnectError("audit_unavailable")
            db.execute(
                "INSERT INTO connect_events "
                "(tenant,actor,operation,event,request_id,terminal) "
                "VALUES(?,?,?,?,?,?)",
                (tenant, actor, name, event, request_id, event != "start"),
            )

    def recent(self, tenant: str, limit: int = 50) -> List[Dict[str, str]]:
        """Return newest events first for a host-selected tenant."""
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ConnectError("invalid")
        with closing(self._open()) as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute(
                    "SELECT created_at,tenant,actor,operation,event,request_id "
                    "FROM connect_events WHERE tenant=? ORDER BY seq DESC LIMIT ?",
                    (tenant, limit),
                )
            ]
