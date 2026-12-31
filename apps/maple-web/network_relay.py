"""Private, disposable relay for synthetic data. Host supplies identity and roles.

The host owns the private directory for the lab lifetime. SQLite serializes
writers. Commit each claim before invoking host code so an interrupted run or
decision stays visibly fenced, even if the callback already had an effect.
"""

from __future__ import annotations

import os
import re
import sqlite3
import stat
import time
from contextlib import closing, contextmanager, suppress
from pathlib import Path
from typing import Any, Callable, Iterator
from uuid import uuid4

__all__ = ["Relay"]

_Record = dict[str, Any]
_MAX_JOBS = 256
_MAX_PEERS = 64
_LEASE_MS = 300_000
_LABEL = re.compile(r"[a-zA-Z0-9_-]{1,128}")
_KEY = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
)
_SELECT_JOBS = """SELECT id,actor,key,topic,peer,release,state,revision,parent,
    created_ms,updated_ms FROM jobs WHERE tenant=?"""
_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    tenant TEXT PRIMARY KEY NOT NULL,
    release INTEGER NOT NULL CHECK(release IN (1,2)),
    paused INTEGER NOT NULL CHECK(paused IN (0,1)),
    revision INTEGER NOT NULL CHECK(revision >= 0)
);
CREATE TABLE IF NOT EXISTS peers (
    tenant TEXT NOT NULL, actor TEXT NOT NULL,
    topic TEXT NOT NULL CHECK(topic IN ('billing','delivery','access')),
    domain TEXT NOT NULL CHECK(domain='partner.test'),
    revision INTEGER NOT NULL CHECK(revision >= 0),
    expires_ms INTEGER NOT NULL,
    PRIMARY KEY(tenant,actor)
);
CREATE TABLE IF NOT EXISTS jobs (
    tenant TEXT NOT NULL, id TEXT NOT NULL, actor TEXT NOT NULL, key TEXT NOT NULL,
    topic TEXT NOT NULL CHECK(topic IN ('billing','delivery','access')),
    peer TEXT NOT NULL CHECK(peer != actor),
    release INTEGER NOT NULL CHECK(release IN (1,2)),
    state TEXT NOT NULL CHECK(state IN ('offered','accepted','running','review',
        'deciding','completed','denied','held')),
    revision INTEGER NOT NULL CHECK(revision >= 0), parent TEXT,
    created_ms INTEGER NOT NULL CHECK(created_ms > 0),
    updated_ms INTEGER NOT NULL CHECK(updated_ms >= created_ms),
    PRIMARY KEY(tenant,id), UNIQUE(tenant,actor,key),
    FOREIGN KEY(tenant,parent) REFERENCES jobs(tenant,id),
    FOREIGN KEY(tenant,peer) REFERENCES peers(tenant,actor)
);
CREATE INDEX IF NOT EXISTS by_tenant ON jobs(tenant);
"""


def _now_ms() -> int:
    return time.time_ns() // 1_000_000


def _label(value: str) -> None:
    if not isinstance(value, str) or not _LABEL.fullmatch(value):
        raise ValueError("invalid host label")


def _topic(topic: str) -> None:
    if topic not in ("billing", "delivery", "access"):
        raise ValueError("unknown topic")


def _check(current: _Record, revision: int, state: str | None = None) -> None:
    if type(revision) is not int or revision < 0:
        raise ValueError("invalid revision")
    if current["revision"] != revision or (state and current["state"] != state):
        raise RuntimeError("stale revision or unexpected state")


def _settings(db: sqlite3.Connection, tenant: str) -> _Record:
    row = db.execute(
        "SELECT release,paused,revision FROM settings WHERE tenant=?", (tenant,)
    ).fetchone()
    if not row:
        return {"release": 1, "paused": False, "revision": 0}
    return dict(row, paused=bool(row["paused"]))


def _job(db: sqlite3.Connection, tenant: str, uid: str) -> _Record:
    if not isinstance(uid, str) or not re.fullmatch("[0-9a-f]{32}", uid):
        raise ValueError("invalid job id")
    row = db.execute(_SELECT_JOBS + " AND id=?", (tenant, uid)).fetchone()
    if not row:
        raise LookupError("unknown job")
    return dict(row)


def _snapshot(db: sqlite3.Connection, tenant: str) -> _Record:
    peers = db.execute(
        """SELECT actor,topic,domain,revision FROM peers
        WHERE tenant=? AND expires_ms>? ORDER BY actor""",
        (tenant, _now_ms()),
    )
    jobs = db.execute(_SELECT_JOBS + " ORDER BY rowid", (tenant,))
    return dict(
        _settings(db, tenant), peers=list(map(dict, peers)), jobs=list(map(dict, jobs))
    )


def _assign(
    db: sqlite3.Connection, tenant: str, actor: str, topic: str, previous: str = ""
) -> str:
    row = db.execute(
        """SELECT actor FROM peers WHERE tenant=? AND topic=?
        AND actor NOT IN (?,?) AND expires_ms>? ORDER BY actor LIMIT 1""",
        (tenant, topic, actor, previous, _now_ms()),
    ).fetchone()
    if not row:
        raise RuntimeError("no eligible partner")
    return str(row["actor"])


def _transition(
    db: sqlite3.Connection,
    tenant: str,
    job: _Record,
    state: str,
    peer: str | None = None,
) -> _Record:
    db.execute(
        """UPDATE jobs SET state=?,peer=?,revision=revision+1,
        updated_ms=max(updated_ms+1,?) WHERE tenant=? AND id=?""",
        (state, peer or job["peer"], _now_ms(), tenant, job["id"]),
    )
    return _job(db, tenant, job["id"])


class Relay:
    """Thread-safe for trusted local hosts using a dedicated POSIX scratch file."""

    def __init__(self, path: Path) -> None:
        if os.name != "posix" or not isinstance(path, Path):
            raise ValueError("expected POSIX relay path")
        self._path = path.absolute()
        self._check_directory()
        with suppress(FileExistsError):
            os.close(os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        self._identity = self._path.lstat()
        with self._connect() as db:
            db.executescript("BEGIN IMMEDIATE;" + _SCHEMA + "COMMIT;")

    def _check_directory(self) -> None:
        directory = self._path.parent.lstat()
        if (
            directory.st_uid != os.geteuid()
            or directory.st_mode != stat.S_IFDIR | 0o700
        ):
            raise PermissionError("expected owner-only lab directory")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self._check_directory()
        file = self._path.lstat()
        if (
            file.st_uid != os.geteuid()
            or file.st_mode != stat.S_IFREG | 0o600
            or file.st_nlink != 1
            or not os.path.samestat(file, self._identity)
        ):
            raise PermissionError("expected original private relay file")
        with closing(sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    @contextmanager
    def _transaction(
        self, tenant: str, *, readonly: bool = False
    ) -> Iterator[sqlite3.Connection]:
        _label(tenant)
        with self._connect() as db, db:
            db.execute("BEGIN" if readonly else "BEGIN IMMEDIATE")
            yield db

    def snapshot(self, tenant: str) -> _Record:
        with self._transaction(tenant, readonly=True) as db:
            return _snapshot(db, tenant)

    def configure(
        self, tenant: str, revision: int, release: int, paused: bool
    ) -> _Record:
        if (
            type(paused) is not bool
            or type(release) is not int
            or release not in (1, 2)
        ):
            raise ValueError("invalid settings")
        with self._transaction(tenant) as db:
            _check(_settings(db, tenant), revision)
            db.execute(
                """INSERT INTO settings (tenant,release,paused,revision)
                VALUES (?,?,?,?)
                ON CONFLICT(tenant) DO UPDATE SET release=excluded.release,
                paused=excluded.paused,revision=excluded.revision""",
                (tenant, release, paused, revision + 1),
            )
            return _snapshot(db, tenant)

    def register(self, tenant: str, actor: str, topic: str, domain: str) -> _Record:
        _label(actor)
        _topic(topic)
        if domain != "partner.test":
            raise PermissionError("untrusted simulated domain")
        with self._transaction(tenant) as db:
            row = db.execute(
                "SELECT revision FROM peers WHERE tenant=? AND actor=?", (tenant, actor)
            ).fetchone()
            if (
                not row
                and db.execute(
                    "SELECT count(*) FROM peers WHERE tenant=?", (tenant,)
                ).fetchone()[0]
                >= _MAX_PEERS
            ):
                raise RuntimeError("peer capacity reached")
            revision = row[0] + 1 if row else 0
            db.execute(
                """INSERT INTO peers (tenant,actor,topic,domain,revision,expires_ms)
                VALUES (?,?,?,?,?,?) ON CONFLICT(tenant,actor) DO UPDATE SET
                topic=excluded.topic, revision=excluded.revision,
                expires_ms=excluded.expires_ms""",
                (tenant, actor, topic, domain, revision, _now_ms() + _LEASE_MS),
            )
            return dict(actor=actor, topic=topic, domain=domain, revision=revision)

    def submit(
        self, tenant: str, actor: str, key: str, topic: str, parent: str | None = None
    ) -> _Record:
        _label(actor)
        _topic(topic)
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            raise ValueError("expected canonical UUID4 key")
        with self._transaction(tenant) as db:
            row = db.execute(
                _SELECT_JOBS + " AND actor=? AND key=?",
                (tenant, actor, key),
            ).fetchone()
            if row:
                if row["topic"] != topic or row["parent"] != parent:
                    raise RuntimeError("key already bound to different intent")
                return dict(row)
            if parent is not None:
                source = _job(db, tenant, parent)
                if source["actor"] != actor:
                    raise PermissionError("expected owner")
                if source["state"] != "completed":
                    raise RuntimeError("branch requires completed job")
            if (
                db.execute(
                    "SELECT count(*) FROM jobs WHERE tenant=?", (tenant,)
                ).fetchone()[0]
                >= _MAX_JOBS
            ):
                raise RuntimeError("job capacity reached")
            peer = _assign(db, tenant, actor, topic)
            uid = uuid4().hex
            now = _now_ms()
            db.execute(
                """INSERT INTO jobs
                (tenant,id,actor,key,topic,peer,release,state,revision,parent,created_ms,updated_ms)
                VALUES (?,?,?,?,?,?,?,'offered',0,?,?,?)""",
                (
                    tenant,
                    uid,
                    actor,
                    key,
                    topic,
                    peer,
                    _settings(db, tenant)["release"],
                    parent,
                    now,
                    now,
                ),
            )
            return _job(db, tenant, uid)

    def accept(
        self, tenant: str, actor: str, uid: str, revision: int, topic: str
    ) -> _Record:
        _label(actor)
        _topic(topic)
        with self._transaction(tenant) as db:
            job = _job(db, tenant, uid)
            _check(job, revision, "offered")
            if (
                job["peer"] != actor
                or job["topic"] != topic
                or not db.execute(
                    """SELECT 1 FROM peers WHERE tenant=? AND actor=?
                    AND topic=? AND expires_ms>?""",
                    (tenant, actor, topic, _now_ms()),
                ).fetchone()
            ):
                raise PermissionError("expected eligible assigned peer")
            return _transition(db, tenant, job, "accepted")

    def reassign(self, tenant: str, actor: str, uid: str, revision: int) -> _Record:
        _label(actor)
        with self._transaction(tenant) as db:
            job = _job(db, tenant, uid)
            if job["actor"] != actor:
                raise PermissionError("expected owner")
            _check(job, revision, "offered")
            peer = _assign(db, tenant, actor, job["topic"], job["peer"])
            return _transition(db, tenant, job, "offered", peer)

    def tick(
        self, tenant: str, uid: str, revision: int, run: Callable[[_Record], str]
    ) -> _Record:
        if not callable(run):
            raise ValueError("missing runner")
        with self._transaction(tenant) as db:
            job = _job(db, tenant, uid)
            _check(job, revision, "accepted")
            if _settings(db, tenant)["paused"]:
                raise RuntimeError("scheduler paused")
            claim = _transition(db, tenant, job, "running")
        return self._finish(tenant, claim, run)

    def decide(
        self,
        tenant: str,
        uid: str,
        revision: int,
        approved: bool,
        apply: Callable[[_Record], None],
    ) -> _Record:
        if type(approved) is not bool or not callable(apply):
            raise ValueError("invalid decision")
        with self._transaction(tenant) as db:
            job = _job(db, tenant, uid)
            _check(job, revision, "review")
            claim = _transition(db, tenant, job, "deciding")
        return self._finish(tenant, claim, apply, "completed" if approved else "denied")

    def _finish(
        self,
        tenant: str,
        claim: _Record,
        callback: Callable[[_Record], str | None],
        decision: str | None = None,
    ) -> _Record:
        try:
            outcome = callback(claim.copy())
            state = decision if decision and outcome is None else "held"
            if decision is None and outcome == "review":
                state = "review"
        except Exception:
            # Unknown host effects must never be retried or expose callback text.
            state = "held"
        with self._transaction(tenant) as db:
            job = _job(db, tenant, claim["id"])
            _check(job, claim["revision"], claim["state"])
            return _transition(db, tenant, job, state)
