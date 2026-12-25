"""Process-safe local queue. At 20,000 records new opens fail, preserving history."""

import os
import re
import secrets
import sqlite3
import stat
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from maple.observe.contract import Event, _END_MS, _identifier, _integer

WINDOW_MS = 86_400_000
_CAPACITY = 20_000
_QUEUES = {
    "errors": "reliability",
    "p95_regression": "reliability",
    "quality_drop": "quality",
    "usage_missing": "billing",
    "pricing_missing": "billing",
}
_INFORMATIONAL = {
    f"insufficient_{period}_{metric}"
    for period in ("baseline", "current")
    for metric in ("quality", "timing")
}


def _alerts(report: dict, tenant: str) -> set[tuple[str, str, str]]:
    """Validate only scorecard metadata used for routing. Never persist metrics."""
    if type(report) is not dict or report.get("tenant") != tenant:
        raise ValueError("expected tenant scorecard")
    _identifier(report["tenant"])
    _integer(report.get("end_ms", -1), _END_MS)
    _integer(report.get("window_ms", -1), WINDOW_MS)
    if report["end_ms"] < 2 * WINDOW_MS or report["window_ms"] != WINDOW_MS:
        raise ValueError("expected 24h scorecard")
    groups = report.get("groups")
    if type(groups) is not list or len(groups) > 4000:
        raise ValueError("invalid scorecard groups")
    result = set()
    for group in groups:
        if type(group) is not dict:
            raise ValueError("invalid group")
        kind, name, alerts = group.get("kind"), group.get("name"), group.get("alerts")
        if type(kind) is not str or kind not in ("workflow", "agent", "model", "eval"):
            raise ValueError("invalid incident kind")
        if type(name) is not str:
            raise ValueError("invalid incident name")
        _identifier(name, optional=kind == "workflow")
        if type(alerts) is not list or len(alerts) > 9:
            raise ValueError("invalid alerts")
        for code in alerts:
            _identifier(code)
            if code in _INFORMATIONAL:
                continue
            if code not in _QUEUES or (_QUEUES[code] == "billing" and kind != "model"):
                raise ValueError("invalid alert code")
            result.add((kind, name, code))
    return result


def _evidence(
    rows: list[Event], start: int, tenant: str
) -> dict[tuple[str, str, str], int]:
    """Newest contributing time per alert, independent of scan time."""
    latest: dict[tuple[str, str, str], int] = {}
    for row in rows:
        if row.tenant != tenant:
            raise ValueError("wrong tenant")
        if row.timestamp_ms < start:
            continue
        name = {"workflow": row.workflow, "model": row.model}.get(row.kind, row.agent)
        for code, applies in (
            ("errors", row.status == "error"),
            ("p95_regression", row.duration_ms is not None),
            ("quality_drop", row.score_bp is not None),
            ("usage_missing", row.kind == "model" and row.prompt_tokens is None),
            ("pricing_missing", row.kind == "model" and not row.rate_id),
        ):
            if applies:
                key = (row.kind, name, code)
                latest[key] = max(latest.get(key, 0), row.timestamp_ms)
    return latest


def _private(path: Path, mode: int) -> None:
    info = path.lstat()
    if (
        info.st_uid != os.geteuid()
        or info.st_mode != mode
        or (stat.S_ISREG(mode) and info.st_nlink != 1)
    ):
        raise ValueError("expected private incident storage")


class Incidents:
    """Each operation owns a short transaction on the trusted local filesystem."""

    def __init__(self, directory: Path, tenant: str) -> None:
        _identifier(tenant)
        if not isinstance(directory, Path):
            raise ValueError("expected tenant directory")
        self._tenant = tenant
        self._path = directory / "incidents.sqlite3"
        try:
            _private(directory, stat.S_IFDIR | 0o700)
            try:
                os.close(
                    os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                )
            except FileExistsError:
                pass
        except OSError as exc:
            raise ValueError("cannot initialize incident storage") from exc
        with self._transaction(initialize=True) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS incidents (
                id TEXT PRIMARY KEY NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
                code TEXT NOT NULL, queue TEXT NOT NULL, last_end_ms INTEGER NOT NULL,
                opened_ms INTEGER NOT NULL,
                acknowledged_ms INTEGER, acknowledged_by TEXT,
                resolved_ms INTEGER, resolved_by TEXT,
                CHECK ((acknowledged_ms IS NULL) = (acknowledged_by IS NULL)),
                CHECK ((resolved_ms IS NULL) = (resolved_by IS NULL)),
                CHECK (resolved_ms IS NULL OR acknowledged_ms IS NOT NULL)
            )""")
            db.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS active ON incidents(kind,name,code)
                          WHERE resolved_ms IS NULL"""
            )
            db.execute("""CREATE INDEX IF NOT EXISTS history
                   ON incidents(kind,name,code,last_end_ms)""")

    @contextmanager
    def _transaction(self, *, initialize: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            _private(self._path.parent, stat.S_IFDIR | 0o700)
            _private(self._path, stat.S_IFREG | 0o600)
            with closing(sqlite3.connect(self._path, timeout=3)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN IMMEDIATE")
                if initialize:
                    db.execute("""CREATE TABLE IF NOT EXISTS owner (
                        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                        tenant TEXT NOT NULL)""")
                    db.execute(
                        "INSERT OR IGNORE INTO owner VALUES(1,?)", (self._tenant,)
                    )
                owner = db.execute(
                    "SELECT tenant FROM owner WHERE singleton=1"
                ).fetchone()
                if not owner or owner[0] != self._tenant:
                    raise ValueError("incident tenant mismatch")
                yield db
        except (sqlite3.Error, OSError) as exc:
            raise ValueError("incident storage unavailable") from exc

    def scan(self, report: dict, rows: list[Event] | None = None) -> int:
        """Open once per active key. Only a newer window can reopen a resolved key."""
        alerts = sorted(_alerts(report, self._tenant))
        window_end = report["end_ms"]
        evidence = (
            _evidence(rows, window_end - WINDOW_MS, self._tenant)
            if rows is not None
            else None
        )
        added = 0
        with self._transaction() as db:
            remaining = (
                _CAPACITY - db.execute("SELECT count(*) FROM incidents").fetchone()[0]
            )
            for key in alerts:
                end = window_end if evidence is None else evidence[key]
                if db.execute(
                    """UPDATE incidents SET last_end_ms=max(last_end_ms,?)
                    WHERE kind=? AND name=? AND code=? AND resolved_ms IS NULL""",
                    (end, *key),
                ).rowcount:
                    continue
                if db.execute(
                    """SELECT 1 FROM incidents
                    WHERE kind=? AND name=? AND code=? AND last_end_ms>=?""",
                    (*key, end),
                ).fetchone():
                    continue
                if added >= remaining:
                    raise ValueError("incident capacity exhausted")
                db.execute(
                    """INSERT INTO incidents
                    (id,kind,name,code,queue,last_end_ms,opened_ms)
                    VALUES(?,?,?,?,?,?,?)""",
                    (
                        secrets.token_hex(16),
                        *key,
                        _QUEUES[key[2]],
                        end,
                        time.time_ns() // 1_000_000,
                    ),
                )
                added += 1
        return added

    def list(self) -> list[dict]:
        with self._transaction() as db:
            return [
                dict(row)
                for row in db.execute("""SELECT id,kind,name,code,queue,opened_ms,
                acknowledged_ms, acknowledged_by, resolved_ms, resolved_by,
                CASE WHEN resolved_ms IS NOT NULL THEN 'resolved'
                     WHEN acknowledged_ms IS NOT NULL THEN 'acknowledged'
                     ELSE 'open' END AS state FROM incidents ORDER BY rowid DESC""")
            ]

    def transition(self, id: str, action: str, principal: str) -> None:
        _identifier(principal)
        if type(id) is not str or not re.fullmatch("[a-f0-9]{32}", id):
            raise ValueError("invalid incident id")
        if action == "acknowledge":
            sql = """UPDATE incidents SET acknowledged_by=?, acknowledged_ms=?
                WHERE id=? AND acknowledged_ms IS NULL"""
        elif action == "resolve":
            sql = """UPDATE incidents SET resolved_by=?, resolved_ms=?
                WHERE id=? AND acknowledged_ms IS NOT NULL AND resolved_ms IS NULL"""
        else:
            raise ValueError("invalid action")
        with self._transaction() as db:
            if not db.execute(
                sql, (principal, time.time_ns() // 1_000_000, id)
            ).rowcount:
                raise ValueError("unknown incident or invalid transition")
