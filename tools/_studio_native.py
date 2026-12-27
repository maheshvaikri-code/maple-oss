"""Native Studio directory for a dedicated PostgreSQL database (ADR 234)."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, cast

from maple.durable.db import DurableError
from tools._studio_directory import Conflict, Directory, DirectoryUnavailable, _text
from tools._studio_shared import _configuration

_SCHEMA = """
CREATE SCHEMA maple_identity;
SET LOCAL search_path TO maple_identity, pg_catalog;
CREATE TABLE state (
    tenant text PRIMARY KEY, version bigint NOT NULL CHECK(version >= 0),
    key_id text NOT NULL CHECK(key_id ~ '^[0-9a-f]{64}$'));
CREATE UNIQUE INDEX singleton ON state ((true));
CREATE TABLE administrators (
    actor text PRIMARY KEY, fingerprint text NOT NULL UNIQUE,
    expires bigint NOT NULL CHECK(expires >= 0), revoked boolean NOT NULL DEFAULT false);
-- The first 64 characters pin the MFA factor, even after a password change.
CREATE UNIQUE INDEX administrator_factor ON administrators(left(fingerprint,64));
CREATE TABLE organizations (
    id text PRIMARY KEY, name text NOT NULL, workspace text UNIQUE NOT NULL,
    folded text NOT NULL UNIQUE, rowid bigint GENERATED ALWAYS AS IDENTITY);
CREATE TABLE roles (
    id text PRIMARY KEY, org text NOT NULL REFERENCES organizations(id),
    name text NOT NULL, access text NOT NULL CHECK(access IN ('read','author','reviewer')),
    folded text NOT NULL, rowid bigint GENERATED ALWAYS AS IDENTITY,
    UNIQUE(org,folded), UNIQUE(org,id));
CREATE TABLE users (
    id text PRIMARY KEY, org text NOT NULL REFERENCES organizations(id),
    username text NOT NULL, active boolean NOT NULL, retired boolean NOT NULL DEFAULT false,
    operator text CHECK(octet_length(operator) BETWEEN 1 AND 63), role text,
    rowid bigint GENERATED ALWAYS AS IDENTITY,
    CHECK((operator IS NULL) = (role IS NULL)),
    CHECK(NOT retired OR (NOT active AND role IS NULL)),
    FOREIGN KEY(org,role) REFERENCES roles(org,id), UNIQUE(org,id));
CREATE UNIQUE INDEX usernames ON users(org,lower(username COLLATE "C"));
CREATE INDEX assigned ON users(role);
CREATE TABLE teams (
    id text PRIMARY KEY, org text NOT NULL REFERENCES organizations(id),
    name text NOT NULL, retired boolean NOT NULL DEFAULT false, folded text NOT NULL,
    rowid bigint GENERATED ALWAYS AS IDENTITY, UNIQUE(org,folded), UNIQUE(org,id));
CREATE TABLE membership (
    org text NOT NULL, team text NOT NULL, "user" text NOT NULL,
    rowid bigint GENERATED ALWAYS AS IDENTITY, PRIMARY KEY(team,"user"),
    FOREIGN KEY(org,team) REFERENCES teams(org,id),
    FOREIGN KEY(org,"user") REFERENCES users(org,id));
CREATE INDEX joined ON membership("user");
CREATE TABLE sessions (
    id text PRIMARY KEY, "user" text NOT NULL REFERENCES users(id),
    created bigint NOT NULL, expires bigint NOT NULL,
    closed integer NOT NULL DEFAULT 0 CHECK(closed IN (0,1)));
CREATE INDEX by_member ON sessions("user");
CREATE INDEX deadline ON sessions(expires);
CREATE TABLE approvals (
    id text PRIMARY KEY, actor text NOT NULL, expires bigint NOT NULL,
    command text NOT NULL, rowid bigint GENERATED ALWAYS AS IDENTITY);
CREATE TABLE audit (
    at bigint NOT NULL, actor text NOT NULL, action text NOT NULL, target text NOT NULL,
    rowid bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY);
CREATE INDEX retirements ON audit(at,target) WHERE action='retire';
"""

# Preserve Python casefold semantics independently of PostgreSQL locale.
_NAMES = {
    "INSERT INTO organizations VALUES (?,?,?)": (
        "INSERT INTO organizations(id,name,workspace,folded) VALUES (?,?,?,?)",
        1,
    ),
    "UPDATE organizations SET name=? WHERE id=?": (
        "UPDATE organizations SET name=?,folded=? WHERE id=?",
        0,
    ),
    "INSERT INTO roles VALUES (?,?,?,?)": (
        "INSERT INTO roles(id,org,name,access,folded) VALUES (?,?,?,?,?)",
        2,
    ),
    "INSERT INTO teams(id,org,name) VALUES (?,?,?)": (
        "INSERT INTO teams(id,org,name,folded) VALUES (?,?,?,?)",
        2,
    ),
}


class _Row:
    """Directory iterates values for joins and uses dict(row) for snapshots."""

    def __init__(self, columns: tuple[str, ...], values: list[Any]) -> None:
        self.columns = columns
        self.values = values

    def keys(self) -> tuple[str, ...]:
        return self.columns

    def __getitem__(self, key: str) -> Any:
        return self.values[self.columns.index(key)]

    def __iter__(self) -> Iterator[Any]:
        return iter(self.values)


class _Adapter:
    """Translate only Directory's static statements. Data remains bound."""

    def __init__(self, cursor: Any) -> None:
        self.cursor = cursor

    def execute(self, sql: str, args: tuple[Any, ...] = ()) -> _Adapter:
        if sql in _NAMES:
            sql, index = _NAMES[sql]
            folded = args[index].casefold()
            args = (args[0], folded, args[1]) if index == 0 else (*args, folded)
        if sql.startswith("SELECT ") and sql.endswith(
            (" FROM organizations", " FROM users", " FROM teams", " FROM roles")
        ):
            sql += " ORDER BY rowid"
        sql = re.sub(r"\buser\b", '"user"', sql)
        sql = (
            sql.replace("min(created+", "least(created+")
            .replace("active=0", "active=false")
            .replace("retired=1", "retired=true")
        )
        self.cursor.execute(sql.replace("?", "%s"), args)
        return self

    def executemany(self, sql: str, rows: Iterable[tuple[str, str, str]]) -> _Adapter:
        if (
            sql
            != "INSERT INTO membership SELECT org,?,id FROM users WHERE org=? AND id=? AND NOT retired"
        ):
            raise ValueError("Unsupported batch operation")
        values = list(rows)
        if not values:
            self.cursor.execute("SELECT 1 WHERE false")
            return self
        team, org, _ = values[0]
        self.cursor.execute(
            """INSERT INTO membership(org,team,"user")
               SELECT u.org,%s,u.id FROM unnest(%s::text[]) WITH ORDINALITY AS m(id,pos)
               JOIN users u ON u.id=m.id WHERE u.org=%s AND NOT u.retired ORDER BY m.pos""",
            (team, [user for _, _, user in values], org),
        )
        return self

    @property
    def rowcount(self) -> int:
        return int(self.cursor.rowcount)

    def fetchone(self) -> Any:
        return self.cursor.fetchone()

    def __iter__(self) -> Iterator[_Row]:
        columns = tuple(col[0] for col in self.cursor.description)
        for values in self.cursor:
            yield _Row(columns, values)


class NativeDirectory(Directory):
    """Thread-safe. One state row serializes changes and pins the active key."""

    shared = True
    native = True

    def __init__(self, path: Path, tenant: str, *, create: bool = False) -> None:
        if os.name != "posix":
            raise ValueError("Private directory requires POSIX permissions")
        self.path = path.absolute()
        self.tenant = _text(tenant)
        self._database, self._key = _configuration(self.path)
        self._key_id = hashlib.sha256(self._key).hexdigest()
        if create:
            try:
                with self._database._transaction() as cur:
                    cur.execute(_SCHEMA)
                    cur.execute(
                        "INSERT INTO state (tenant,version,key_id) VALUES (%s,0,%s)",
                        (self.tenant, self._key_id),
                    )
            except DurableError:
                raise DirectoryUnavailable(
                    "Cannot initialize native directory"
                ) from None
        else:
            with self._cursor():
                pass

    @contextmanager
    def _cursor(self, *, write: bool = False) -> Iterator[Any]:
        try:
            cfg = _configuration(self.path)
        except ValueError:
            raise DirectoryUnavailable("Directory configuration unavailable") from None
        if cfg != (self._database, self._key):
            raise DirectoryUnavailable("Directory configuration changed")
        try:
            with self._database._transaction() as cur:
                cur.execute("SET LOCAL search_path TO maple_identity, pg_catalog")
                cur.execute(
                    "SELECT tenant,key_id FROM state FOR UPDATE"
                    if write
                    else "SELECT tenant,key_id FROM state FOR SHARE"
                )
                rows = cur.fetchall()
                if (
                    len(rows) != 1
                    or rows[0][0] != self.tenant
                    or not hmac.compare_digest(rows[0][1], self._key_id)
                ):
                    raise DirectoryUnavailable("Directory binding mismatch")
                yield cur
        except DurableError as exc:
            cause = exc.__context__
            detail = cause.args[0] if cause and cause.args else None
            code = detail.get("C") if isinstance(detail, dict) else None
            if code == "23505":
                raise Conflict("Name or workspace already reserved") from None
            if code in ("23502", "23503", "23514"):
                raise ValueError("Invalid directory reference or access") from None
            raise DirectoryUnavailable("Native directory unavailable") from None

    @contextmanager
    def _transaction(
        self, *, write: bool = False, create: bool = False
    ) -> Iterator[tuple[sqlite3.Connection, int]]:
        if create:
            raise ValueError("Use constructor for initialization")
        with self._cursor(write=write) as cur:
            cur.execute("SELECT version FROM state")
            yield cast(sqlite3.Connection, _Adapter(cur)), cur.fetchone()[0]
