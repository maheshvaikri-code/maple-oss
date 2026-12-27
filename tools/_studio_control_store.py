"""Local synthetic fleet history. Each operation owns one SQLite transaction."""

from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator

_MINUTE = 60_000
_REMINDER = 5 * _MINUTE
_PENDING = 5 * _MINUTE
_MUTE = 15 * _MINUTE
_SCHEMA = (
    "CREATE TABLE state(scope TEXT PRIMARY KEY NOT NULL, clock INTEGER NOT NULL)",
    "CREATE TABLE clusters(name TEXT PRIMARY KEY NOT NULL, muted INTEGER NOT NULL "
    "DEFAULT 0)",
    "CREATE TABLE pending(cluster TEXT PRIMARY KEY NOT NULL REFERENCES clusters,"
    "id TEXT UNIQUE NOT NULL, author TEXT NOT NULL, expires INTEGER NOT NULL)",
    "CREATE TABLE incidents(cluster TEXT NOT NULL REFERENCES clusters, code TEXT NOT "
    "NULL,"
    "severity TEXT NOT NULL CHECK(severity IN ('warning','critical')), since INTEGER "
    "NOT NULL,"
    "sent INTEGER NOT NULL, PRIMARY KEY(cluster,code))",
    "CREATE TABLE points(cluster TEXT NOT NULL REFERENCES clusters, minute INTEGER "
    "NOT NULL,"
    "at INTEGER NOT NULL, payload TEXT NOT NULL CHECK(length(payload)<=4096), PRIMARY "
    "KEY(cluster,minute))",
    "CREATE INDEX expiry ON points(minute)",
    "CREATE TABLE events(at INTEGER NOT NULL,cluster TEXT NOT NULL REFERENCES clusters,"
    "code TEXT NOT NULL,status TEXT NOT NULL)",
    "CREATE TABLE outbox(at INTEGER NOT NULL,cluster TEXT NOT NULL REFERENCES clusters,"
    "code TEXT NOT NULL,status TEXT NOT NULL,id TEXT UNIQUE NOT NULL)",
)


def _private(path: Path, *, directory: bool = False) -> None:
    info = path.lstat()
    expected = stat.S_IFDIR | 0o700 if directory else stat.S_IFREG | 0o600
    if (
        info.st_uid != os.geteuid()
        or info.st_mode != expected
        or (not directory and info.st_nlink != 1)
    ):
        raise ValueError(
            "Use an owner-only Studio directory (0700) and single-link file (0600)"
        )


def _event(
    db: sqlite3.Connection, at: int, cluster: str, code: str, status: str
) -> None:
    values = (at, cluster, code, status)
    db.execute("INSERT INTO events VALUES (?,?,?,?)", values)
    db.execute(
        "DELETE FROM events WHERE rowid <= (SELECT rowid FROM events ORDER BY rowid "
        "DESC LIMIT 1 OFFSET 200)"
    )
    if status in ("warning", "critical", "resolved", "reminder"):
        db.execute(
            "INSERT INTO outbox VALUES (?,?,?,?,?)", (*values, secrets.token_hex(16))
        )
        db.execute(
            "DELETE FROM outbox WHERE rowid <= (SELECT rowid FROM outbox ORDER BY "
            "rowid DESC LIMIT 1 OFFSET 200)"
        )


def _update(db: sqlite3.Connection, cluster: str, signals: dict, now: int) -> None:
    active = {
        r["code"]: r
        for r in db.execute(
            "SELECT code,severity,sent FROM incidents WHERE cluster=?", (cluster,)
        )
    }
    muted = db.execute(
        "SELECT muted FROM clusters WHERE name=?", (cluster,)
    ).fetchone()[0]
    changed = False
    for code in sorted(active.keys() | signals.keys()):
        severity = signals.get(code)
        if severity == "unknown":
            continue
        old = active.get(code)
        if old and old["severity"] == severity:
            if (
                severity == "warning"
                and now >= muted
                and now - old["sent"] >= _REMINDER
            ):
                db.execute(
                    "UPDATE incidents SET sent=? WHERE cluster=? AND code=?",
                    (now, cluster, code),
                )
                _event(db, now, cluster, code, "reminder")
            continue
        if severity == "warning" or (old and old["severity"] == "warning"):
            changed = True
        if severity:
            db.execute(
                "INSERT OR REPLACE INTO incidents VALUES (?,?,?,?,?)",
                (cluster, code, severity, now, now),
            )
        else:
            db.execute(
                "DELETE FROM incidents WHERE cluster=? AND code=?", (cluster, code)
            )
        _event(db, now, cluster, code, severity or "resolved")
    if changed:
        db.execute("UPDATE clusters SET muted=0 WHERE name=?", (cluster,))
        if db.execute("DELETE FROM pending WHERE cluster=?", (cluster,)).rowcount:
            _event(db, now, cluster, "pause", "cancelled")


class Store:
    """Thread/process-safe journal for one explicit roster in a private directory."""

    def __init__(
        self,
        path: Path,
        tenant: str,
        workspace: str,
        clusters: list[str],
        *,
        scope: str = "",
    ) -> None:
        if (
            os.name != "posix"
            or not 1 <= len(clusters) <= 8
            or any(not re.fullmatch("[a-z][a-z0-9-]{0,31}", c) for c in clusters)
            or clusters != sorted(set(clusters))
        ):
            raise ValueError("Expected a private POSIX journal and sorted unique fleet")
        self.path = path.absolute()
        self._clusters = tuple(clusters)
        self._scope = json.dumps([1, tenant, workspace, clusters, scope])
        with self._transaction(0, initialize=True):
            pass

    @contextmanager
    def _transaction(
        self, now: int, *, initialize: bool = False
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
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                schema = tuple(
                    r[0]
                    for r in db.execute(
                        "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY "
                        "rowid LIMIT 9"
                    )
                )
                if not schema and initialize:
                    for sql in _SCHEMA:
                        db.execute(sql)
                    db.execute("INSERT INTO state VALUES (?,0)", (self._scope,))
                    db.executemany(
                        "INSERT INTO clusters(name) VALUES (?)",
                        ((c,) for c in self._clusters),
                    )
                elif schema != _SCHEMA:
                    raise ValueError("Invalid Studio journal schema")
                state = db.execute("SELECT scope,clock FROM state LIMIT 2").fetchall()
                roster = tuple(
                    r[0]
                    for r in db.execute(
                        "SELECT name FROM clusters ORDER BY name LIMIT 9"
                    )
                )
                if (
                    len(state) != 1
                    or state[0][0] != self._scope
                    or roster != self._clusters
                    or type(state[0][1]) is not int
                ):
                    raise ValueError("Studio journal scope mismatch")
                now = max(now, state[0][1])
                if now > state[0][1]:
                    db.execute("UPDATE state SET clock=?", (now,))
                    db.execute(
                        "DELETE FROM points WHERE minute<=?", (now // _MINUTE - 1440,)
                    )
                    db.execute(
                        "UPDATE clusters SET muted=0 WHERE muted>0 AND muted<=?", (now,)
                    )
                    for row in db.execute(
                        "SELECT cluster FROM pending WHERE expires<=?", (now,)
                    ):
                        _event(db, now, row[0], "pause", "expired")
                    db.execute("DELETE FROM pending WHERE expires<=?", (now,))
                yield db, now
        except (sqlite3.Error, OSError, OverflowError, RecursionError) as exc:
            raise ValueError("Cannot access private Studio journal") from exc

    def record(self, cluster: str, point: dict, signals: dict, now: int) -> None:
        """Accept ordered observations per cluster, keeping the latest per UTC "
        "minute."""
        at = point["at"]
        if cluster not in self._clusters or not 0 <= at <= now:
            raise ValueError("Invalid cluster or sample time")
        minute = at // _MINUTE
        with self._transaction(now) as (db, now):
            latest = db.execute(
                "SELECT at FROM points WHERE cluster=? ORDER BY minute DESC LIMIT 1",
                (cluster,),
            ).fetchone()
            if minute <= now // _MINUTE - 1440 or latest and at <= latest[0]:
                return
            db.execute(
                "INSERT OR REPLACE INTO points VALUES (?,?,?,?)",
                (cluster, minute, at, json.dumps(point, allow_nan=False)),
            )
            _update(db, cluster, signals, now)

    def read(self, now: int) -> dict:
        """Return one consistent snapshot without exposing member identifiers."""
        with self._transaction(now) as (db, now):
            rows = {}
            for name, muted, token, expires in db.execute(
                "SELECT name,muted,id,expires FROM clusters LEFT JOIN pending ON "
                "name=cluster ORDER BY name"
            ):
                rows[name] = dict(
                    name=name,
                    points=[],
                    open=[],
                    muted_until=muted,
                    pending=dict(id=token, expires=expires) if token else None,
                )
            for cluster, payload in db.execute(
                "SELECT cluster,payload FROM points ORDER BY cluster,minute LIMIT 11521"
            ):
                point = json.loads(payload)
                if (
                    cluster not in rows
                    or not isinstance(point, dict)
                    or len(rows[cluster]["points"]) >= 1440
                ):
                    raise ValueError("Invalid journal observation")
                rows[cluster]["points"].append(point)
            for cluster, code, severity, since in db.execute(
                "SELECT cluster,code,severity,since FROM incidents ORDER BY "
                "cluster,code"
            ):
                if cluster not in rows:
                    raise ValueError("Invalid incident cluster")
                rows[cluster]["open"].append(
                    dict(code=code, severity=severity, since=since)
                )
            return dict(
                at=now,
                clusters=list(rows.values()),
                events=[
                    dict(r)
                    for r in db.execute(
                        "SELECT at,cluster,code,status FROM events ORDER BY rowid "
                        "DESC LIMIT 200"
                    )
                ],
                outbox=[
                    dict(r)
                    for r in db.execute(
                        "SELECT at,cluster,code,status,id FROM outbox ORDER BY rowid "
                        "DESC LIMIT 200"
                    )
                ],
            )

    def command(
        self, cluster: str, role: str, member: str, body: dict, now: int
    ) -> None:
        """Use server-authenticated membership to request or decide a reminder pause."""
        op = body.get("op") if isinstance(body, dict) else None
        if (
            cluster not in self._clusters
            or not re.fullmatch("[a-f0-9]{32}", member)
            or op not in ("request", "approve", "reject")
        ):
            raise ValueError("Invalid pause command")
        with self._transaction(now) as (db, now):
            if role == "author" and op == "request" and set(body) == {"op"}:
                if db.execute(
                    "INSERT INTO pending SELECT name,?,?,? FROM clusters WHERE name=? "
                    "AND muted=0 AND EXISTS (SELECT 1 FROM incidents WHERE "
                    "cluster=name AND severity='warning') ON CONFLICT(cluster) DO "
                    "NOTHING",
                    (secrets.token_hex(16), member, now + _PENDING, cluster),
                ).rowcount:
                    _event(db, now, cluster, "pause", "requested")
                    return
            elif (
                role == "reviewer"
                and op in ("approve", "reject")
                and set(body) == {"op", "id"}
                and isinstance(body["id"], str)
                and re.fullmatch("[a-f0-9]{32}", body["id"])
            ):
                if db.execute(
                    "DELETE FROM pending WHERE cluster=? AND id=? AND author<>?",
                    (cluster, body["id"], member),
                ).rowcount:
                    if op == "approve":
                        db.execute(
                            "UPDATE clusters SET muted=? WHERE name=?",
                            (now + _MUTE, cluster),
                        )
                    _event(
                        db,
                        now,
                        cluster,
                        "pause",
                        "approved" if op == "approve" else "rejected",
                    )
                    return
        # Commit expiry and clock advancement even when a stale request is rejected.
        raise ValueError("Unauthorized, unavailable or expired pause request")
