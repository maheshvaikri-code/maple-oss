"""Private replicated Observe outbox on stable, local POSIX storage.

Use a dedicated existing 0700 directory per tenant and producer (operator
slugs). outbox.sqlite3 pins both ordered loopback ports and the first signing
key digest permanently. Supply a random 32-byte key and a 64-lowercase-hex
producer token. Protect the directory and tunnels as described in ADR 199.
At 10,000 pending events enqueue refuses new IDs. After both confirmations
the collectors own replay history. A crash can replay the same signed bytes.
"""

import hashlib
import os
import re
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import ops_sender
from enterprise import _slug
from maple.observe import Event, sign
from maple.observe.ledger import _open_lock
from ops_incidents import _private

_CAPACITY = 10_000


class Buffer:
    """SQLite serializes enqueues. A directory lock serializes drainers only."""

    def __init__(
        self, directory: Path, tenant: str, producer: str, ports: list[int]
    ) -> None:
        if (
            not isinstance(directory, Path)
            or type(tenant) is not str
            or type(producer) is not str
            or type(ports) is not list
            or len(ports) != 2
            or any(type(p) is not int or not 1 <= p <= 65535 for p in ports)
            or ports[0] == ports[1]
        ):
            raise ValueError("invalid outbox configuration")
        self._route = (_slug(tenant), _slug(producer), ports[0], ports[1])
        self._path = directory.absolute() / "outbox.sqlite3"
        with self._transaction(initialize=True):
            pass

    @contextmanager
    def _transaction(self, *, initialize: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            _private(self._path.parent, stat.S_IFDIR | 0o700)
            if initialize:
                try:
                    os.close(
                        os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                    )
                except FileExistsError:
                    pass
            _private(self._path, stat.S_IFREG | 0o600)
            uri = self._path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db, db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if initialize and not version and not self._path.stat().st_size:
                    db.execute("PRAGMA user_version=1")
                    db.execute("""CREATE TABLE route (
                        id INTEGER PRIMARY KEY CHECK(id=1), tenant TEXT NOT NULL,
                        producer TEXT NOT NULL, first INTEGER NOT NULL,
                        second INTEGER NOT NULL, digest BLOB)""")
                    db.execute(
                        "INSERT INTO route VALUES(1,?,?,?,?,NULL)",
                        self._route,
                    )
                    db.execute("""CREATE TABLE pending (
                        seq INTEGER PRIMARY KEY AUTOINCREMENT,
                        event TEXT UNIQUE NOT NULL,
                        batch BLOB NOT NULL, missing INTEGER NOT NULL DEFAULT 3
                        CHECK(missing BETWEEN 1 AND 3))""")
                elif version != 1:
                    raise ValueError("unsupported outbox version")
                route = db.execute(
                    "SELECT tenant,producer,first,second FROM route"
                ).fetchone()
                if route != self._route:
                    raise ValueError("outbox route mismatch")
                yield db
        except (OSError, sqlite3.Error):
            raise ValueError("outbox storage unavailable") from None

    @property
    def pending(self) -> int:
        """Count events still missing at least one confirmation."""
        with self._transaction() as db:
            return int(db.execute("SELECT count(*) FROM pending").fetchone()[0])

    def enqueue(self, event: Event, key: bytes) -> None:
        """Commit one immutable signed event. Coalesce identical pending retries."""
        if (
            type(event) is not Event
            or (event.tenant, event.producer) != self._route[:2]
        ):
            raise ValueError("invalid outbox origin")
        batch = sign([event], key)
        if len(batch) > ops_sender._MAX_BATCH:
            raise ValueError("outbox event too large")
        digest = hashlib.sha256(key).digest()
        with self._transaction() as db:
            db.execute("UPDATE route SET digest=? WHERE digest IS NULL", (digest,))
            if db.execute("SELECT digest FROM route").fetchone()[0] != digest:
                raise ValueError("outbox key mismatch")
            old = db.execute(
                "SELECT batch FROM pending WHERE event=?", (event.event_id,)
            ).fetchone()
            if old:
                if old[0] != batch:
                    raise ValueError("conflicting outbox event")
                return
            if db.execute("SELECT count(*) FROM pending").fetchone()[0] >= _CAPACITY:
                raise ValueError("outbox full")
            db.execute(
                "INSERT INTO pending(event,batch) VALUES(?,?)", (event.event_id, batch)
            )

    def drain(self, token: str, limit: int = 20) -> dict[str, int]:
        """Try 1..1000 events per leg, stopping each leg at its first gap."""
        if (
            type(limit) is not int
            or not 1 <= limit <= 1000
            or type(token) is not str
            or not re.fullmatch("[a-f0-9]{64}", token)
        ):
            raise ValueError("invalid drain parameters")
        confirmed = failed = 0
        try:
            with _open_lock(self._path.parent):
                for bit, port in zip((1, 2), self._route[2:]):
                    with self._transaction() as db:
                        rows = db.execute(
                            "SELECT seq,batch FROM pending WHERE missing & ? "
                            "ORDER BY seq LIMIT ?",
                            (bit, limit),
                        ).fetchall()
                    for seq, batch in rows:
                        try:
                            result = ops_sender.send(batch, token, [port])
                            if result["added"] > 1:
                                raise ValueError("invalid single-event receipt")
                        except ValueError:
                            failed += 1
                            break
                        self._confirm(seq, bit)
                        confirmed += 1
        except OSError:
            raise ValueError("outbox lock unavailable") from None
        return dict(
            attempted=confirmed + failed,
            confirmed=confirmed,
            failed=failed,
            pending=self.pending,
        )

    def _confirm(self, seq: int, bit: int) -> None:
        with self._transaction() as db:
            db.execute(
                "DELETE FROM pending WHERE seq=? AND missing=?",
                (seq, bit),
            )
            db.execute(
                "UPDATE pending SET missing=missing-? WHERE seq=?",
                (bit, seq),
            )
