"""Private Studio directory on a trusted POSIX host (ADR 232).

Callers authenticate actors and bind SCIM to one organization. Names are
trimmed printable strings of 1–128 characters. Operator logins must also
fit PostgreSQL's 63-byte identifier limit. Retired names stay reserved.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
import time
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator
from uuid import uuid4

_IDLE = 900
_LIFETIME = 8 * 3600
_SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE state (tenant TEXT PRIMARY KEY NOT NULL, version INTEGER NOT NULL);
CREATE TABLE organizations (
    id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL COLLATE folded UNIQUE,
    workspace TEXT NOT NULL UNIQUE);
CREATE TABLE roles (
    id TEXT PRIMARY KEY NOT NULL, org TEXT NOT NULL REFERENCES organizations(id),
    name TEXT NOT NULL COLLATE folded,
    access TEXT NOT NULL CHECK(access IN ('read','author','reviewer')),
    UNIQUE(org,name), UNIQUE(org,id));
CREATE TABLE users (
    id TEXT PRIMARY KEY NOT NULL, org TEXT NOT NULL REFERENCES organizations(id),
    username TEXT NOT NULL COLLATE NOCASE,
    active INTEGER NOT NULL CHECK(active IN (0,1)),
    retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN (0,1)),
    operator TEXT, role TEXT, CHECK((operator IS NULL) = (role IS NULL)),
    CHECK(NOT retired OR (NOT active AND role IS NULL)),
    FOREIGN KEY(org,role) REFERENCES roles(org,id),
    UNIQUE(org,username), UNIQUE(org,id));
CREATE INDEX assigned ON users(role);
CREATE TABLE teams (
    id TEXT PRIMARY KEY NOT NULL, org TEXT NOT NULL REFERENCES organizations(id),
    name TEXT NOT NULL COLLATE folded,
    retired INTEGER NOT NULL DEFAULT 0 CHECK(retired IN (0,1)),
    UNIQUE(org,name), UNIQUE(org,id));
CREATE TABLE membership (
    org TEXT NOT NULL, team TEXT NOT NULL, user TEXT NOT NULL, PRIMARY KEY(team,user),
    FOREIGN KEY(org,team) REFERENCES teams(org,id),
    FOREIGN KEY(org,user) REFERENCES users(org,id));
CREATE INDEX joined ON membership(user);
CREATE TABLE sessions (
    id TEXT PRIMARY KEY NOT NULL, user TEXT NOT NULL REFERENCES users(id),
    created INTEGER NOT NULL, expires INTEGER NOT NULL,
    closed INTEGER NOT NULL DEFAULT 0);
CREATE INDEX live ON sessions(user) WHERE closed=0;
CREATE INDEX deadline ON sessions(expires) WHERE closed=0;
CREATE TABLE approvals (
    id TEXT PRIMARY KEY, actor TEXT NOT NULL, expires INTEGER NOT NULL,
    command TEXT NOT NULL);
CREATE TABLE audit (
    at INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
    target TEXT NOT NULL);
"""
_FIELDS = {
    "organization": "name workspace",
    "rename": "id name",
    "user": "org username active",
    "active": "id active",
    "retire": "id",
    "role": "org name access",
    "access": "id access",
    "assign": "id operator role",
    "team": "org name members",
    "members": "id members",
    "revoke": "id",
}


class DirectoryUnavailable(ValueError):
    """The configured directory cannot serve this operation."""


class Conflict(RuntimeError):
    """Reload the directory before retrying a stale or duplicate edit."""


def _text(value: object) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 128
        or not value.isprintable()
        or value.strip() != value
    ):
        raise ValueError(
            "Expected 1–128 printable characters without surrounding spaces"
        )
    return value


def _validate(actor: str, command: dict) -> str:
    op = command.get("op") if isinstance(command, dict) else None
    if (
        not isinstance(op, str)
        or op not in _FIELDS
        or set(command) != {"op", *_FIELDS[op].split()}
    ):
        raise ValueError("Invalid directory command")
    if actor != "admin" and not (
        actor == "scim" and op in ("user", "active", "team", "members", "retire")
    ):
        raise ValueError("Unauthorized directory command")
    for key, value in command.items():
        if key == "active":
            if type(value) is not bool:
                raise ValueError("Expected a boolean")
        elif key == "members":
            if (
                not isinstance(value, list)
                or len(value) > 1000
                or len({_text(member) for member in value}) != len(value)
            ):
                raise ValueError("Expected up to 1000 distinct members")
        elif key in ("operator", "role") and value == "":
            continue
        else:
            _text(value)
    if "workspace" in command and not re.fullmatch(
        "[A-Za-z0-9_-]{1,100}", command["workspace"]
    ):
        raise ValueError("Invalid workspace")
    if "username" in command and not re.fullmatch(
        "[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}", command["username"]
    ):
        raise ValueError("Invalid username")
    if op == "assign" and (
        bool(command["operator"]) != bool(command["role"])
        or len(command["operator"].encode()) > 63
    ):
        raise ValueError(
            "Provide a role and a PostgreSQL login of up to 63 bytes, or clear both"
        )
    return op


def _folded(left: str, right: str) -> int:
    a, b = left.casefold(), right.casefold()
    return (a > b) - (a < b)


def _audit(db: sqlite3.Connection, actor: str, action: str, target: str) -> None:
    db.execute(
        "INSERT INTO audit VALUES (?,?,?,?)", (int(time.time()), actor, action, target)
    )


def _require(cursor: sqlite3.Cursor) -> None:
    if cursor.rowcount != 1:
        raise ValueError("Unknown or unavailable directory entry")


def _members(db: sqlite3.Connection, team: str, members: list[str]) -> None:
    row = db.execute(
        "SELECT org FROM teams WHERE id=? AND NOT retired", (team,)
    ).fetchone()
    if not row:
        raise ValueError("Unknown team")
    db.execute("DELETE FROM membership WHERE team=?", (team,))
    added = db.executemany(
        "INSERT INTO membership SELECT org,?,id FROM users "
        "WHERE org=? AND id=? AND NOT retired",
        ((team, row[0], user) for user in members),
    )
    if added.rowcount != len(members):
        raise ValueError("Unknown member in organization")


def _edit(db: sqlite3.Connection, op: str, c: dict) -> str:
    target = c.get("id") or uuid4().hex
    if op == "organization":
        db.execute(
            "INSERT INTO organizations VALUES (?,?,?)",
            (target, c["name"], c["workspace"]),
        )
    elif op == "rename":
        _require(
            db.execute(
                "UPDATE organizations SET name=? WHERE id=?", (c["name"], target)
            )
        )
    elif op == "user":
        db.execute(
            "INSERT INTO users(id,org,username,active) VALUES (?,?,?,?)",
            (target, c["org"], c["username"], c["active"]),
        )
    elif op == "role":
        db.execute(
            "INSERT INTO roles VALUES (?,?,?,?)",
            (target, c["org"], c["name"], c["access"]),
        )
    elif op == "access":
        _require(
            db.execute("UPDATE roles SET access=? WHERE id=?", (c["access"], target))
        )
        db.execute(
            "UPDATE sessions SET closed=1 WHERE closed=0 "
            "AND user IN (SELECT id FROM users WHERE role=?)",
            (target,),
        )
    elif op in ("team", "members"):
        if op == "team":
            db.execute(
                "INSERT INTO teams(id,org,name) VALUES (?,?,?)",
                (target, c["org"], c["name"]),
            )
        _members(db, target, c["members"])
    elif op == "revoke":
        _require(
            db.execute(
                "UPDATE sessions SET closed=1 WHERE id=? AND closed=0 AND expires>?",
                (target, int(time.time())),
            )
        )
    else:
        if op == "assign":
            _require(
                db.execute(
                    "UPDATE users SET operator=?,role=? WHERE id=? AND NOT retired",
                    (c["operator"] or None, c["role"] or None, target),
                )
            )
        elif op == "active":
            _require(
                db.execute(
                    "UPDATE users SET active=? WHERE id=? AND NOT retired",
                    (c["active"], target),
                )
            )
            if c["active"]:
                return target
        elif db.execute(
            "UPDATE teams SET retired=1 WHERE id=? AND NOT retired", (target,)
        ).rowcount:
            db.execute("DELETE FROM membership WHERE team=?", (target,))
            return target
        else:
            _require(
                db.execute(
                    "UPDATE users SET active=0,retired=1,operator=NULL,role=NULL "
                    "WHERE id=? AND NOT retired",
                    (target,),
                )
            )
            db.execute("DELETE FROM membership WHERE user=?", (target,))
        db.execute("UPDATE sessions SET closed=1 WHERE closed=0 AND user=?", (target,))
    return target


class Directory:
    """Thread-safe via a separate connection and transaction per operation."""

    shared = False

    def __init__(self, path: Path, tenant: str, *, create: bool = False) -> None:
        if os.name != "posix":
            raise ValueError("Private directory requires POSIX permissions")
        self.path = path.absolute()
        self.tenant = _text(tenant)
        with self._transaction(create=create):
            pass

    @contextmanager
    def _transaction(
        self, *, write: bool = False, create: bool = False
    ) -> Iterator[tuple[sqlite3.Connection, int]]:
        try:
            parent = self.path.parent.lstat()
            if (
                not stat.S_ISDIR(parent.st_mode)
                or parent.st_uid != os.geteuid()
                or stat.S_IMODE(parent.st_mode) != 0o700
            ):
                raise ValueError("Use a private directory owned by this account (0700)")
            if create:
                os.close(
                    os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                )
            info = self.path.lstat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_nlink != 1
            ):
                raise ValueError(
                    "Use a private regular file owned by this account (0600)"
                )
            with closing(
                sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)
            ) as db, db:
                db.row_factory = sqlite3.Row
                db.create_collation("folded", _folded)
                db.execute("PRAGMA foreign_keys=ON")
                if create:
                    db.executescript(_SCHEMA)
                    db.execute("INSERT INTO state VALUES (?,0)", (self.tenant,))
                else:
                    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                state = db.execute("SELECT tenant,version FROM state").fetchall()
                if (
                    len(state) != 1
                    or state[0][0] != self.tenant
                    or type(state[0][1]) is not int
                ):
                    raise ValueError("Invalid directory or tenant mismatch")
                yield db, state[0][1]
        except sqlite3.IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise Conflict("Name or workspace already reserved") from exc
            raise ValueError("Invalid directory reference or access") from exc
        except (sqlite3.Error, OSError) as exc:
            raise ValueError("Cannot access private Studio directory") from exc

    def snapshot(self) -> dict:
        """Read a consistent administrative view including the latest 200 events."""
        with self._transaction() as (db, version):

            def rows(sql: str, *params: object) -> list[dict]:
                return [dict(row) for row in db.execute(sql, params)]

            users = rows(
                "SELECT id,org,username,active,retired,"
                "coalesce(operator,'') AS operator,coalesce(role,'') AS role FROM users"
            )
            for user in users:
                user.update(active=bool(user["active"]), retired=bool(user["retired"]))
            teams = rows("SELECT id,org,name,retired FROM teams")
            groups: dict[str, list[str]] = {team["id"]: [] for team in teams}
            for team_id, user_id in db.execute(
                "SELECT team,user FROM membership ORDER BY rowid"
            ):
                groups[team_id].append(user_id)
            for team in teams:
                team.update(retired=bool(team["retired"]), members=groups[team["id"]])
            extra = {}
            if self.shared:
                extra["approvals"] = [
                    dict(id=i, actor=a, expires=e, command=json.loads(c))
                    for i, a, e, c in db.execute(
                        "SELECT id,actor,expires,command FROM approvals WHERE expires>? ORDER BY rowid",
                        (int(time.time()),),
                    )
                ]
            return dict(
                **extra,
                tenant=self.tenant,
                version=version,
                organizations=rows("SELECT id,name,workspace FROM organizations"),
                users=users,
                teams=teams,
                roles=rows("SELECT id,org,name,access FROM roles"),
                sessions=rows(
                    "SELECT id,user,created,expires FROM sessions "
                    "WHERE closed=0 AND expires>?",
                    int(time.time()),
                ),
                audit=rows(
                    "SELECT at,actor,action,target FROM audit "
                    "ORDER BY rowid DESC LIMIT 200"
                ),
            )

    def change(self, actor: str, version: int, command: dict) -> str:
        """Apply one validated, version-checked change and return its target."""
        named = self.shared and re.fullmatch(
            r"admin:[a-z0-9][a-z0-9_.@-]{0,127}", actor
        )
        if self.shared and actor != "scim" and not named:
            raise ValueError("Named administrator required")
        decision = (
            named
            and isinstance(command, dict)
            and command.get("op") in ("approve", "reject")
        )
        if decision:
            if set(command) != {"op", "id"}:
                raise ValueError("Invalid decision")
            _text(command["id"])
            op = command["op"]
        else:
            op = _validate("admin" if named else actor, command)
        with self._transaction(write=True) as (db, current):
            if type(version) is not int or version != current:
                raise Conflict("Directory changed, refresh and retry")
            if self.shared:
                now = int(time.time())
                db.execute("DELETE FROM approvals WHERE expires<=?", (now,))
                if decision:
                    ticket = _text(command["id"])
                    row = db.execute(
                        "SELECT actor,command FROM approvals WHERE id=?", (ticket,)
                    ).fetchone()
                    if not row:
                        raise Conflict("Request unavailable")
                    if row[0] == actor:
                        raise ValueError("Independent administrator required")
                    db.execute("DELETE FROM approvals WHERE id=?", (ticket,))
                    _audit(db, actor, op, ticket)
                    if op == "reject":
                        return ticket
                    command = json.loads(row[1])
                    op = _validate("admin", command)
                elif op == "access" or (op == "assign" and command["role"]):
                    # Validate the exact edit against current constraints without granting it.
                    db.execute("SAVEPOINT preview")
                    _edit(db, op, command)
                    db.execute("ROLLBACK TO preview")
                    db.execute("RELEASE preview")
                    if (
                        db.execute("SELECT count(*) FROM approvals").fetchone()[0]
                        >= 100
                    ):
                        raise Conflict("Approval queue full")
                    ticket = uuid4().hex
                    db.execute(
                        "INSERT INTO approvals VALUES (?,?,?,?)",
                        (ticket, actor, now + 900, json.dumps(command)),
                    )
                    _audit(db, actor, "request_" + op, ticket)
                    return ticket
                if op != "revoke":
                    db.execute("DELETE FROM approvals")
            target = _edit(db, op, command)
            if op != "revoke":
                db.execute(
                    "UPDATE state SET version=version+1 WHERE tenant=?", (self.tenant,)
                )
            action = op
            if op == "active":
                action = "reactivate" if command["active"] else "suspend"
            elif op == "assign" and not command["role"]:
                action = "unassign"
            elif op == "access":
                action = "access_" + command["access"]
            _audit(db, actor, action, target)
            return target

    def open_session(self, user: str, workspace: str, operator: str, role: str) -> str:
        """Bind an authenticated database profile to its assigned access ceiling."""
        with self._transaction(write=True) as (db, _):
            if (
                role not in ("author", "reviewer")
                or not db.execute(
                    """SELECT 1 FROM users u
                       JOIN organizations o ON o.id=u.org JOIN roles r ON r.id=u.role
                   WHERE u.id=? AND u.active AND NOT u.retired
                      AND o.workspace=? AND u.operator=?
                   AND r.access IN ('read',?)""",
                    (_text(user), _text(workspace), _text(operator), role),
                ).fetchone()
            ):
                raise ValueError("Directory access denied")
            session = uuid4().hex
            now = int(time.time())
            db.execute(
                "INSERT INTO sessions(id,user,created,expires) VALUES (?,?,?,?)",
                (session, user, now, now + _IDLE),
            )
            _audit(db, "operator", "login", user)
            return session

    def check(self, session: str, *, touch: bool = False) -> str:
        """Recheck live access, optionally extending only the idle deadline."""
        with self._transaction(write=touch) as (db, _):
            now = int(time.time())
            row = db.execute(
                """SELECT r.access FROM sessions s
                   JOIN users u ON u.id=s.user JOIN roles r ON r.id=u.role
                   WHERE s.id=? AND s.closed=0 AND s.created<=?
                      AND s.expires>? AND u.active AND NOT u.retired""",
                (_text(session), now, now),
            ).fetchone()
            if not row:
                raise ValueError("Session unavailable")
            if touch:
                db.execute(
                    "UPDATE sessions SET expires=min(created+?,?) WHERE id=?",
                    (_LIFETIME, now + _IDLE, session),
                )
            return str(row[0])

    def close_session(self, session: str) -> None:
        """Close a session once, even after administrative revocation."""
        with self._transaction(write=True) as (db, _):
            if db.execute(
                "UPDATE sessions SET closed=1 WHERE id=? AND closed=0",
                (_text(session),),
            ).rowcount:
                _audit(db, "operator", "logout", session)

    def event(self, actor: str, action: str, target: str) -> None:
        """Record an authentication event without accepting arbitrary audit text."""
        with self._transaction(write=True) as (db, _):
            if not (
                (
                    (
                        actor == "admin"
                        if not self.shared
                        else bool(
                            re.fullmatch(r"admin:[a-z0-9][a-z0-9_.@-]{0,127}", actor)
                        )
                    )
                    and target == "admin"
                    and action in ("denied", "login", "logout")
                )
                or (
                    actor == "operator"
                    and action == "denied"
                    and db.execute(
                        "SELECT 1 FROM users WHERE id=?", (_text(target),)
                    ).fetchone()
                )
            ):
                raise ValueError("Invalid audit event")
            _audit(db, actor, action, target)

    def prune(self, days: int) -> tuple[int, int, int]:
        """Remove retired records and expired sessions under the configured policy."""
        if not self.shared or type(days) is not int or not 1 <= days <= 3650:
            raise ValueError("Expected a shared retention period of 1–3650 days")
        cutoff = int(time.time()) - days * 86400
        with self._transaction(write=True) as (db, _):
            sessions = db.execute(
                "DELETE FROM sessions WHERE expires<=?", (cutoff,)
            ).rowcount
            users = db.execute(
                """DELETE FROM users WHERE retired AND id IN
                   (SELECT target FROM audit WHERE action='retire' AND at<=?)
                   AND id NOT IN (SELECT user FROM sessions)""",
                (cutoff,),
            ).rowcount
            teams = db.execute(
                """DELETE FROM teams WHERE retired AND id IN
                   (SELECT target FROM audit WHERE action='retire' AND at<=?)""",
                (cutoff,),
            ).rowcount
            db.execute("DELETE FROM approvals WHERE expires<=?", (int(time.time()),))
            if users or teams:
                db.execute("UPDATE state SET version=version+1")
                db.execute("DELETE FROM approvals")
            if users or teams or sessions:
                _audit(db, "maintenance", "prune", "directory")
            return users, teams, sessions
