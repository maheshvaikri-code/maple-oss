"""Run python -m tools.durable_reseed_drill for disposable local failover.

The controller injects a primary stop and gates its own promotion. It never
accepts a DSN or restarts the fenced primary. Cold reseeding adds downtime.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, sleep

from maple.durable import Database
from maple.durable.readiness import promotion_report

from .durable_replication_drill import _require_sync, _scalar, _seed
from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)


@dataclass(frozen=True)
class _Watermark:
    cluster: int
    timeline: int
    position: int


def _watermark(db: Database, *, standby: bool = False) -> _Watermark:
    if standby:
        query = """
            SELECT CASE WHEN pg_is_in_recovery() THEN
              json_build_array(system_identifier, timeline_id,
                pg_wal_lsn_diff(pg_last_wal_replay_lsn(), '0/0')::bigint) END
            FROM pg_control_system(), pg_control_checkpoint()
        """
    else:
        query = """
            SELECT CASE WHEN NOT pg_is_in_recovery() THEN
              json_build_array(system_identifier, timeline_id,
                pg_wal_lsn_diff(pg_current_wal_flush_lsn(), '0/0')::bigint) END
            FROM pg_control_system(), pg_control_checkpoint()
        """
    values = _scalar(db, query)
    if (
        not isinstance(values, list)
        or len(values) != 3
        or not all(type(n) is int and n > 0 for n in values)
    ):
        raise RuntimeError("missing WAL evidence")
    return _Watermark(*values)


def _replay(peer: Database, target: _Watermark) -> None:
    deadline = monotonic() + 15
    while monotonic() < deadline:
        seen = _watermark(peer, standby=True)
        if seen.cluster != target.cluster or seen.timeline != target.timeline:
            raise RuntimeError("wrong cluster or timeline")
        if seen.position >= target.position:
            return
        sleep(0.1)
    raise RuntimeError("incomplete WAL replay")


def _streaming_pair(leader: Database, follower: Database) -> _Watermark:
    _require_sync(leader)
    target = _watermark(leader)
    received = _scalar(
        follower,
        """
        SELECT (SELECT received_tli FROM pg_stat_wal_receiver
                WHERE status = 'streaming')
    """,
    )
    if type(received) is not int or received != target.timeline:
        raise RuntimeError("unexpected receiver timeline")
    return target


def _failover(
    primary: Path,
    standby: Path,
    peer: Database,
    target: _Watermark,
    receipts: dict[str, object],
) -> None:
    first = receipts.get("first")
    if len(receipts) != 1 or not isinstance(first, dict) or not first.get("run_id"):
        raise RuntimeError("missing receipt evidence")
    pidfile = primary / "postmaster.pid"
    pid = int(pidfile.read_text().splitlines()[0])
    if pid <= 1:
        raise RuntimeError("invalid postmaster PID")
    _command("pg_ctl", "-D", str(primary), "-w", "-m", "immediate", "stop")
    if pidfile.exists() or (primary / ".s.PGSQL.5432").exists():
        raise RuntimeError("primary shutdown incomplete")
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        pass
    else:
        raise RuntimeError("primary process still present")
    _replay(peer, target)
    _reconcile(peer, receipts)
    high, low = divmod(target.position, 1 << 32)
    report = promotion_report(
        peer,
        writer_fenced=True,
        dispatch_stopped=True,
        receipt_ids=(first["run_id"],),
        required_lsn=f"{high:X}/{low:X}",
    )
    if report.blockers:
        raise RuntimeError(f"promotion blocked: {report.blockers}")
    _command("pg_ctl", "-D", str(standby), "-w", "promote")
    if _scalar(peer, "SELECT pg_is_in_recovery()") is not False:
        raise RuntimeError("promotion incomplete")


def _reseed(promoted: Path, fresh: Path) -> None:
    # Both postmasters have stopped. Never copy data from the old timeline.
    if (promoted / "postmaster.pid").exists() or (promoted / "standby.signal").exists():
        raise RuntimeError("expected a stopped, promoted server")
    shutil.copytree(promoted, fresh)
    with (fresh / "postgresql.conf").open("a") as config:
        config.write(
            f"\nprimary_conninfo='host={promoted} port=5432 user=replicator "
            "application_name=maple_peer connect_timeout=2'\n"
        )
    (fresh / "standby.signal").touch()
    with (promoted / "postgresql.conf").open("a") as config:
        config.write(
            "\nprimary_conninfo=''\nsynchronous_standby_names='FIRST 1 (maple_peer)'\n"
        )


def _ancestry(data: Path, parent: _Watermark, child: _Watermark) -> None:
    # The disposable lab has exactly one fork. It must include the last receipt.
    history = data / "pg_wal" / f"{child.timeline:08X}.history"
    entry = re.fullmatch(
        r"(\d+)\s+([0-9A-F]{1,8})/([0-9A-F]{1,8})[ \t]+.*",
        history.read_text().strip(),
    )
    if not entry or int(entry[1]) != parent.timeline:
        raise RuntimeError("wrong timeline parent")
    fork = (int(entry[2], 16) << 32) + int(entry[3], 16)
    if (
        child.cluster != parent.cluster
        or child.timeline <= parent.timeline
        or not parent.position <= fork <= child.position
    ):
        raise RuntimeError("inconsistent timeline fork")


def main() -> None:
    """Exercise automatic promotion, cold reseeding and synchronous dispatch."""
    root = Path(tempfile.mkdtemp(prefix="maple-reseed-", dir="/tmp"))
    print(f"private reseed lab retained at {root}", flush=True)
    primary, standby, fresh = root / "primary", root / "standby", root / "fresh"
    ledger = root / "receipts.json"
    _seed(primary, standby)
    with _server(primary) as source, _server(standby) as peer:
        _require_sync(source)
        first = _client(source).submit("first", "echo", "1", "first", _PLAN)
        ledger.write_text(json.dumps({"first": first}))
        target = _streaming_pair(source, peer)
        start = monotonic()
        _failover(primary, standby, peer, target, json.loads(ledger.read_text()))
        print(f"primary fenced, receipt reconciled, promoted through {target}")

    _reseed(standby, fresh)
    with _server(standby) as leader, _server(fresh) as follower:
        current = _streaming_pair(leader, follower)
        _ancestry(standby, target, current)
        _replay(follower, current)
        _reconcile(leader, json.loads(ledger.read_text()))
        _reconcile(follower, json.loads(ledger.read_text()))
        print(
            f"synchronous peer restored after {monotonic() - start:.3f}s on {current}"
        )
        _dispatch(leader, "first", first["run_id"])
        second = _client(leader).submit("second", "echo", "1", "second", _PLAN)
        ledger.write_text(json.dumps({"first": first, "second": second}))
        _dispatch(leader, "second", second["run_id"])
        _replay(follower, _streaming_pair(leader, follower))
        receipts = json.loads(ledger.read_text())
        if receipts != {"first": first, "second": second}:
            raise RuntimeError("inconsistent receipt ledger")
        _reconcile(follower, receipts)
        for key, receipt in receipts.items():
            if _client(follower).result(receipt["run_id"]) != {"echo": key}:
                raise RuntimeError("result mismatch on replacement")
    print("2/2 receipts and results on replacement, all servers stopped")


if __name__ == "__main__":
    main()
