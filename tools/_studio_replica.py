"""Single-supervisor PostgreSQL 17 lab. No supplied paths or DSNs.

Only call promote after all gateway activity has stopped. A failed attempt
ends the experiment. This local directory fence assumes a trusted host.
"""

from __future__ import annotations

import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, sleep
from typing import Iterator

from maple.durable.db import Database, DurableError
from tools.durable_replication_drill import _require_sync, _scalar, _seed
from tools.durable_restore_drill import _command, _server


def _snapshot(db: Database) -> dict:
    # First column is the primary key on each of these bounded drill tables.
    rows = {}
    with db._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        for table in ("credentials", "ledger", "events", "batches", "jobs"):
            cur.execute(f"SELECT * FROM maple_lifecycle.{table} ORDER BY 1")
            rows[table] = cur.fetchall()
    return rows


def _await_replay(standby: Database, target: str) -> None:
    deadline = monotonic() + 15
    while monotonic() < deadline:
        with standby._transaction() as cur:
            cur.execute(
                """SELECT pg_is_in_recovery(), pg_is_wal_replay_paused(),
                          pg_last_wal_replay_lsn() >= %s::pg_lsn""",
                (target,),
            )
            recovering, paused, caught_up = cur.fetchone()
            if not recovering or paused:
                raise RuntimeError("standby WAL replay unavailable")
            if caught_up:
                return
        sleep(0.05)
    raise RuntimeError("standby WAL replay unconfirmed")


def _fence(primary: Database, data: Path) -> None:
    # pg_ctl must confirm process exit. Never infer shutdown from a failed query.
    _command("pg_ctl", "-w", "-t", "30", "-D", str(data), "-m", "immediate", "stop")
    if (data / "postmaster.pid").exists() or (data / ".s.PGSQL.5432").exists():
        raise RuntimeError("writer shutdown unconfirmed")
    try:
        _scalar(primary, "SELECT 1")
    except DurableError as exc:
        if exc.code != "UNSAFE_SOCKET":
            raise
    else:
        raise RuntimeError("writer remains reachable")
    data.rename(data.with_name("offline"))
    if data.exists() or not (data.with_name("offline") / "PG_VERSION").is_file():
        raise RuntimeError("writer storage fence unconfirmed")


@dataclass
class _Replica:
    primary: Database
    standby: Database
    _root: Path
    _attempted: bool = False

    def promote(self) -> Database:
        """Verify a quiescent pair and permanently retire the original writer."""
        if self._attempted:
            raise RuntimeError("promotion already attempted")
        self._attempted = True
        _require_sync(self.primary)
        expected = _snapshot(self.primary)
        target = _scalar(self.primary, "SELECT pg_current_wal_flush_lsn()::text")
        _await_replay(self.standby, target)
        if _snapshot(self.standby) != expected:
            raise RuntimeError("lifecycle parity check failed")
        _fence(self.primary, self._root / "primary")
        _await_replay(self.standby, target)
        if _snapshot(self.standby) != expected:
            raise RuntimeError("lifecycle parity lost after fencing")
        _command(
            "pg_ctl", "-w", "-t", "30", "-D", str(self._root / "standby"), "promote"
        )
        if (
            _scalar(self.standby, "SELECT pg_is_in_recovery()")
            or _snapshot(self.standby) != expected
        ):
            raise RuntimeError("promoted writer failed verification")
        return self.standby


@contextmanager
def replica() -> Iterator[_Replica]:
    """Yield a private synchronous pair for a caller-installed Life authority."""
    root = Path(tempfile.mkdtemp(prefix="studio-replica-", dir="/tmp"))
    primary, standby = root / "primary", root / "standby"
    try:
        _seed(primary, standby)
        with _server(primary) as source, _server(standby) as peer:
            _require_sync(source)
            if not _scalar(peer, "SELECT pg_is_in_recovery()"):
                raise RuntimeError("standby expected in recovery")
            yield _Replica(source, peer, root)
    finally:
        # Retain the lab on uncertain shutdown. Never remove live storage.
        if not any(root.glob("*/postmaster.pid")):
            shutil.rmtree(root)
