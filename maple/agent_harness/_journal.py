# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private, disposable SQLite journal for a trusted local host."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator
from uuid import uuid4

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY NOT NULL,
    tenant TEXT NOT NULL,
    actor TEXT NOT NULL,
    request_key TEXT NOT NULL,
    goal TEXT NOT NULL,
    team TEXT NOT NULL,
    budget INTEGER NOT NULL CHECK (budget BETWEEN 1 AND 1000000),
    reserve INTEGER NOT NULL CHECK (reserve BETWEEN 1 AND 1000000),
    spent INTEGER NOT NULL DEFAULT 0 CHECK (spent BETWEEN 0 AND budget),
    parent TEXT REFERENCES runs(id),
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN
        ('queued','running','held','failed','review','completed','denied')),
    revision INTEGER NOT NULL DEFAULT 0 CHECK (revision >= 0),
    reviewer TEXT CHECK (reviewer <> actor),
    frames TEXT NOT NULL DEFAULT '[]',
    CHECK ((reviewer IS NOT NULL) = (status IN ('completed','denied'))),
    UNIQUE(tenant, actor, request_key)
);
CREATE INDEX IF NOT EXISTS runs_by_tenant ON runs(tenant);
"""
_SELECT = """SELECT id,actor,goal,team,budget,reserve,spent,parent,status,
                   revision,reviewer,frames FROM runs WHERE tenant=?"""
_Detail = Dict[str, Any]


def _label(value: str) -> None:
    if type(value) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError("invalid label")


def _text(value: str, limit: int) -> None:
    if (
        type(value) is not str
        or len(value) > limit
        or not value.strip()
        or len(value.encode()) > limit
    ):
        raise ValueError("invalid text")


def _uid(value: str) -> None:
    if type(value) is not str or not re.fullmatch("[0-9a-f]{32}", value):
        raise ValueError("invalid run ID")


def _detail(row: sqlite3.Row) -> _Detail:
    detail = dict(row)
    for field in ("team", "frames"):
        detail[field] = json.loads(detail[field])
    return detail


def _get(db: sqlite3.Connection, tenant: str, uid: str) -> _Detail:
    _label(tenant)
    _uid(uid)
    row = db.execute(_SELECT + " AND id=?", (tenant, uid)).fetchone()
    if row is None:
        raise LookupError("run not found")
    return _detail(row)


class Journal:
    """Thread-safe. The trusted host maintains a stable private directory."""

    def __init__(self, path: Path) -> None:
        if os.name != "posix" or not isinstance(path, Path):
            raise ValueError("expected a local POSIX path")
        self._path = path.absolute()
        self._check_parent()
        try:
            fd = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            # Never close a second descriptor to an open DB (POSIX record locks).
            pass
        else:
            os.close(fd)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def _check_parent(self) -> None:
        parent = self._path.parent.lstat()
        if (
            not stat.S_ISDIR(parent.st_mode)
            or parent.st_uid != os.geteuid()
            or parent.st_mode & 0o077
        ):
            raise PermissionError("journal requires a private directory")

    @contextmanager
    def _connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        self._check_parent()
        info = self._path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
        ):
            raise PermissionError("journal requires a private regular file")
        with closing(
            sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True)
        ) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                # Serialize before reading the current revision, even across processes.
                db.execute("BEGIN IMMEDIATE")
            yield db

    def bind(self, profile: str) -> None:
        """Serialize first registration with any simultaneous reopen."""
        with self._connect(write=True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS profile (config TEXT NOT NULL)")
            row = db.execute("SELECT config FROM profile").fetchone()
            if row is None:
                if db.execute("SELECT 1 FROM runs LIMIT 1").fetchone():
                    raise RuntimeError("unbound journal contains prior runs")
                db.execute("INSERT INTO profile VALUES (?)", (profile,))
            elif row[0] != profile:
                raise RuntimeError("journal profile mismatch")

    def get(self, tenant: str, uid: str) -> _Detail:
        with self._connect() as db:
            return _get(db, tenant, uid)

    def history(self, tenant: str) -> list[_Detail]:
        _label(tenant)
        with self._connect() as db:
            return [
                _detail(row)
                for row in db.execute(
                    _SELECT + " ORDER BY rowid DESC LIMIT 50", (tenant,)
                )
            ]

    def submit(
        self,
        tenant: str,
        actor: str,
        key: str,
        goal: str,
        team: list[str],
        budget: int,
        reserve: int,
        parent: str | None = None,
    ) -> _Detail:
        for label in (tenant, actor, key):
            _label(label)
        _text(goal, 1024)
        if type(team) is not list or not 1 <= len(team) <= 8:
            raise ValueError("expected one to eight specialists")
        team = team.copy()
        for specialist in team:
            _label(specialist)
        for cost in (budget, reserve):
            if type(cost) is not int or not 1 <= cost <= 1_000_000:
                raise ValueError("invalid cost")
        if parent is not None:
            _uid(parent)
        with self._connect(write=True) as db:
            row = db.execute(
                _SELECT + " AND actor=? AND request_key=?", (tenant, actor, key)
            ).fetchone()
            if row is not None:
                previous = _detail(row)
                # The immutable request fields are the exact fingerprint.
                fields = ("goal", "team", "budget", "reserve", "parent")
                if tuple(previous[k] for k in fields) != (
                    goal,
                    team,
                    budget,
                    reserve,
                    parent,
                ):
                    raise RuntimeError("request key reused with different input")
                return previous
            if parent is not None:
                source = _get(db, tenant, parent)
                if source["actor"] != actor:
                    raise PermissionError("only the owner may branch")
                if source["status"] != "completed":
                    raise RuntimeError("branch requires a completed run")
            uid = uuid4().hex
            db.execute(
                """INSERT INTO runs(id,tenant,actor,request_key,goal,
                                   team,budget,reserve,parent)
                          VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    uid,
                    tenant,
                    actor,
                    key,
                    goal,
                    json.dumps(team),
                    budget,
                    reserve,
                    parent,
                ),
            )
            return _get(db, tenant, uid)

    @contextmanager
    def _transition(
        self, tenant: str, uid: str, revision: int, expected: str
    ) -> Iterator[_Detail]:
        if type(revision) is not int or revision < 0:
            raise ValueError("invalid revision")
        with self._connect(write=True) as db:
            run = _get(db, tenant, uid)
            if run["revision"] != revision or run["status"] != expected:
                raise RuntimeError("stale revision or unexpected state")
            yield run
            run["revision"] += 1
            db.execute(
                """UPDATE runs SET status=?,revision=?,spent=?,frames=?,reviewer=?
                          WHERE tenant=? AND id=?""",
                (
                    run["status"],
                    run["revision"],
                    run["spent"],
                    json.dumps(run["frames"]),
                    run["reviewer"],
                    tenant,
                    uid,
                ),
            )

    def claim(self, tenant: str, uid: str, revision: int) -> _Detail:
        with self._transition(tenant, uid, revision, "queued") as run:
            if run["spent"] + run["reserve"] > run["budget"]:
                run["status"] = "failed"
            else:
                run["spent"] += run["reserve"]
                run["status"] = "running"
        return run

    def fail(self, tenant: str, uid: str, revision: int) -> _Detail:
        with self._transition(tenant, uid, revision, "running") as run:
            run["status"] = "held"
        return run

    def finish(
        self, tenant: str, uid: str, revision: int, result: dict[str, Any]
    ) -> _Detail:
        if type(result) is not dict or result.keys() != {
            "text",
            "route",
            "tokens",
            "attempts",
            "dropped",
        }:
            raise ValueError("invalid frame")
        result = result.copy()
        _label(result["route"])
        _text(result["text"], 4096)
        for field in ("tokens", "attempts", "dropped"):
            if type(result[field]) is not int or result[field] < 0:
                raise ValueError("invalid frame count")
        with self._transition(tenant, uid, revision, "running") as run:
            frames = run["frames"]
            if (
                result["tokens"] > run["reserve"]
                or not 1 <= result["attempts"] <= 8
                or result["dropped"] > len(frames)
            ):
                raise ValueError("frame exceeds step limits")
            run["spent"] -= run["reserve"] - result["tokens"]
            frames.append(result)
            run["status"] = "review" if len(frames) == len(run["team"]) else "queued"
        return run

    def decide(
        self, tenant: str, actor: str, uid: str, revision: int, approved: bool
    ) -> _Detail:
        _label(actor)
        if type(approved) is not bool:
            raise ValueError("expected boolean approval")
        with self._transition(tenant, uid, revision, "review") as run:
            if actor == run["actor"]:
                raise PermissionError("independent reviewer required")
            run["status"] = "completed" if approved else "denied"
            run["reviewer"] = actor
        return run
