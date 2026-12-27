"""Readback gates for a frozen, bounded Life lab. Caller owns fencing and transport.

Raise RuntimeError on a failed invariant, DurableError on database failure.
No check authorizes promotion or excludes concurrent writers by itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from maple.durable.db import Database


@dataclass(frozen=True)
class Snapshot:
    sid: str
    timeline: int
    lsn: str
    digest: str


def _identity(cur: Any, *, peer: bool = False) -> str:
    cur.execute("SET LOCAL search_path = pg_catalog")
    cur.execute("SET LOCAL TIME ZONE 'UTC'")
    cur.execute("SET LOCAL datestyle = 'ISO, YMD'")
    cur.execute("SET LOCAL bytea_output = 'hex'")
    cur.execute("""
        SELECT system_identifier::text, pg_is_in_recovery(),
               current_setting('transaction_read_only') = 'on',
               current_setting('fsync') = 'on'
               AND current_setting('full_page_writes') = 'on'
               AND current_setting('synchronous_commit') = 'on'
        FROM pg_control_system()
    """)
    sid, recovery, readonly, durable = cur.fetchone()
    if recovery is not peer or readonly is not peer or durable is not True:
        raise RuntimeError("unexpected database role or durability")
    return str(sid)


def _digest(cur: Any) -> str:
    # One statement gives all five tables one MVCC snapshot. Sequences are
    # non-MVCC. With admissions frozen, compare the WAL-reserved upper bound:
    # replay may already have advanced last_value by log_cnt unused entries.
    cur.execute("""
        SELECT encode(sha256(convert_to(json_build_array(
            (SELECT json_agg(c ORDER BY digest) FROM maple_lifecycle.credentials c),
            (SELECT row_to_json(l) FROM maple_lifecycle.ledger l),
            (SELECT json_agg(e ORDER BY version) FROM maple_lifecycle.events e),
            (SELECT json_agg(b ORDER BY batch COLLATE "C") FROM maple_lifecycle.batches b),
            (SELECT json_agg(j ORDER BY seq) FROM maple_lifecycle.jobs j),
            last_value + log_cnt, is_called, row_to_json(s)
        )::text, 'UTF8')), 'hex')
        FROM maple_lifecycle.jobs_seq_seq, pg_sequence s
        WHERE seqrelid = 'maple_lifecycle.jobs_seq_seq'::regclass
          AND seqincrement = 1 AND seqcache = 1 AND NOT seqcycle
          AND EXISTS (SELECT FROM maple_lifecycle.ledger)
    """)
    row = cur.fetchone()
    if not row:
        raise RuntimeError("missing Life authority or unexpected sequence")
    return str(row[0])


def capture(primary: Database) -> Snapshot:
    """Record the source after withdrawing gateways and draining writes."""
    with primary._transaction() as cur:
        sid = _identity(cur)
        digest = _digest(cur)
        cur.execute("""
            SELECT target::text, left(pg_walfile_name(target), 8),
                   (SELECT count(*) = 1 AND bool_and(
                       application_name IN ('maple_peer', 'maplepeer')
                       AND state = 'streaming' AND sync_state = 'sync'
                       AND flush_lsn IS NOT NULL)
                    FROM pg_stat_replication)
            FROM (SELECT pg_current_wal_flush_lsn() AS target) w
        """)
        lsn, timeline, sync = cur.fetchone()
        if sync is not True:
            raise RuntimeError("expected one synchronous streaming standby")
        return Snapshot(sid, int(timeline, 16), lsn, digest)


def _replay(cur: Any, snapshot: Snapshot) -> None:
    cur.execute(
        """
        SELECT pg_is_in_recovery() AND NOT pg_is_wal_replay_paused()
           AND timeline_id = %s
           AND NOT EXISTS (SELECT FROM pg_stat_wal_receiver
                           WHERE received_tli IS DISTINCT FROM %s
                              OR written_lsn > pg_last_wal_replay_lsn())
           AND pg_last_wal_replay_lsn() >= %s::pg_lsn
           AND pg_last_wal_replay_lsn() >= pg_last_wal_receive_lsn()
        FROM pg_control_checkpoint()
    """,
        (snapshot.timeline, snapshot.timeline, snapshot.lsn),
    )
    if cur.fetchone()[0] is not True:
        raise RuntimeError("standby timeline or WAL replay unconfirmed")


def check_peer(standby: Database, snapshot: Snapshot) -> bool:
    """Require replay before reading state, then check again for new backlog."""
    with standby._transaction() as cur:
        if _identity(cur, peer=True) != snapshot.sid:
            raise RuntimeError("wrong database cluster")
        _replay(cur, snapshot)
        if _digest(cur) != snapshot.digest:
            raise RuntimeError("standby Life parity lost")
        _replay(cur, snapshot)
    return True


def check_promoted(current: Database, snapshot: Snapshot) -> bool:
    """Confirm an immediate descendant and its fork point before admission."""
    with current._transaction() as cur:
        if _identity(cur) != snapshot.sid:
            raise RuntimeError("wrong database cluster")
        # The control checkpoint can lag promotion. Read the current WAL
        # timeline and its own history instead of assuming parent + 1.
        cur.execute(
            """
            SELECT left(pg_walfile_name(pg_current_wal_flush_lsn()), 8),
                   pg_last_wal_replay_lsn() >= %s::pg_lsn
                   AND pg_last_wal_replay_lsn() >= pg_last_wal_receive_lsn()
        """,
            (snapshot.lsn,),
        )
        timeline, replayed = cur.fetchone()
        if replayed is not True or int(timeline, 16) <= snapshot.timeline:
            raise RuntimeError("new writable timeline unconfirmed")
        cur.execute(
            "SELECT pg_read_file(%s, 0, 65537)", (f"pg_wal/{timeline}.history",)
        )
        history = cur.fetchone()[0]
        lines = [
            line
            for line in history.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        if not lines or len(history.encode()) > 65536:
            raise RuntimeError("invalid timeline history")
        fields = lines[-1].split(None, 2)
        if len(fields) != 3 or fields[0] != str(snapshot.timeline):
            raise RuntimeError("wrong timeline parent")
        cur.execute(
            "SELECT %s::pg_lsn BETWEEN %s::pg_lsn AND pg_current_wal_flush_lsn()",
            (fields[1], snapshot.lsn),
        )
        if cur.fetchone()[0] is not True:
            raise RuntimeError("wrong timeline fork point")
        if _digest(cur) != snapshot.digest:
            raise RuntimeError("promoted Life parity lost")
    return True
