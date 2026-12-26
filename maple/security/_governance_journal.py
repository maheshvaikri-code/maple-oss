# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Tenant-local admission evidence. See ADR 227 for trust assumptions."""

from __future__ import annotations

import hmac
import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import time
from typing import Iterator

from maple._sqlite_schema import schema

from .access_policy import Permission
from .access_token import is_identifier

_SCHEMA = (
    "CREATE TABLE settings (binding TEXT PRIMARY KEY NOT NULL)",
    """CREATE TABLE decisions (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),
    outcome TEXT NOT NULL CHECK (outcome IN ('allowed', 'denied')),
    classification TEXT NOT NULL CHECK (classification IN
        ('unknown','public','internal','confidential','restricted')),
    reviewed INTEGER NOT NULL CHECK (reviewed IN (0,1)),
    actor_tag TEXT NOT NULL CHECK (length(actor_tag) = 64),
    resource_tag TEXT NOT NULL CHECK (length(resource_tag) = 64)
)""",
    "CREATE INDEX expiry ON decisions(timestamp)",
)


@dataclass(frozen=True)
class AuditRecord:
    """One policy decision. Both pseudonyms remain sensitive personal data."""

    sequence: int
    timestamp: int
    version: int
    outcome: str
    classification: str
    reviewed: bool
    actor_tag: str
    resource_tag: str


def _positive(value: int) -> bool:
    return type(value) is int and 0 < value < 2**63


class AuditJournal:
    """Thread-safe evidence store in a trusted private directory.

    Construct once to provision a new file. Protect the file and key separately.
    Schedule maintain() even while idle. Read and maintenance errors propagate.
    """

    def __init__(
        self,
        path: Path,
        *,
        tenant: str,
        key: bytes,
        retention_seconds: int,
        capacity: int = 10000,
    ) -> None:
        if not is_identifier(tenant) or type(key) is not bytes or len(key) < 32:
            raise ValueError("Expected a tenant identifier and at least 32 key bytes")
        if not _positive(retention_seconds) or not _positive(capacity):
            raise ValueError("Retention and capacity must be positive SQLite integers")
        self._tenant = tenant
        self._key = key
        self._retention = retention_seconds
        self._capacity = capacity
        self._binding = self._tag("journal-v1", len(key), retention_seconds, capacity)
        # Only provisioning can create a file. Later opens must fail on loss.
        self._path = path.absolute()
        self._uri = self._path.as_uri() + "?mode=rw"
        try:
            self._path.touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            self.maintain()
        else:
            with self._transaction(create=True):
                pass

    @property
    def tenant(self) -> str:
        """The only tenant whose decisions may be recorded here."""
        return self._tenant

    def _tag(self, domain: str, *fields: object) -> str:
        data = json.dumps((domain, self.tenant, *fields), ensure_ascii=False)
        return hmac.digest(self._key, data.encode(), "sha256").hex()

    @contextmanager
    def _transaction(
        self, *, create: bool = False
    ) -> Iterator[tuple[sqlite3.Connection, int, int]]:
        if self._path.is_symlink() or not self._path.is_file():
            raise ValueError("Expected a regular journal file")
        with closing(sqlite3.connect(self._uri, uri=True, timeout=1)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            db.execute("BEGIN IMMEDIATE")
            if db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger'"
            ).fetchone():
                raise ValueError("Unexpected journal trigger")
            if schema(db, *_SCHEMA, create=create):
                db.execute("INSERT INTO settings VALUES (?)", (self._binding,))
            settings = db.execute("SELECT binding FROM settings").fetchmany(2)
            if len(settings) != 1 or not hmac.compare_digest(
                settings[0][0], self._binding
            ):
                raise ValueError("Journal configuration mismatch")
            now = int(time())
            purged = db.execute(
                "DELETE FROM decisions WHERE timestamp <= ?", (now - self._retention,)
            ).rowcount
            yield db, now, purged

    def record(
        self,
        permission: Permission,
        *,
        version: int,
        outcome: str,
        classification: str,
        reviewed: bool,
    ) -> bool:
        """Acknowledge only committed decisions. Never evict unexpired evidence."""
        if (
            not isinstance(permission, Permission)
            or permission.tenant != self.tenant
            or not _positive(version)
            or type(reviewed) is not bool
            or type(outcome) is not str
            or outcome not in ("allowed", "denied")
            or type(classification) is not str
            or classification
            not in ("unknown", "public", "internal", "confidential", "restricted")
        ):
            return False
        try:
            actor = self._tag("actor", permission.subject, permission.client_id)
            resource = self._tag(
                "resource", permission.method, permission.path, permission.scope
            )
            with self._transaction() as (db, now, _):
                if (
                    db.execute("SELECT count(*) FROM decisions").fetchone()[0]
                    >= self._capacity
                ):
                    return False
                inserted = db.execute(
                    """INSERT INTO decisions
                       (timestamp, version, outcome, classification, reviewed,
                        actor_tag, resource_tag)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        now,
                        version,
                        outcome,
                        classification,
                        int(reviewed),
                        actor,
                        resource,
                    ),
                ).rowcount
            return inserted == 1
        except (sqlite3.Error, ValueError, TypeError, OSError):
            return False

    def maintain(self) -> int:
        """Remove expired evidence and return the number of removed records."""
        with self._transaction() as (_, _, purged):
            return purged

    def snapshot(self) -> tuple[AuditRecord, ...]:
        """Read retained decisions in insertion order after enforcing retention."""
        with self._transaction() as (db, _, _):
            return tuple(
                AuditRecord(
                    row[0], row[1], row[2], row[3], row[4], bool(row[5]), row[6], row[7]
                )
                for row in db.execute("SELECT * FROM decisions ORDER BY sequence")
            )
