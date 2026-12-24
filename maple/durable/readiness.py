# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Read-only database operator reports. Neither report authorizes an action."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .db import Database, DurableError

_RUN_ID = re.compile("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_MAX_RECEIPTS = 100_000


@dataclass(frozen=True)
class PromotionReport:
    """Database-wide observations for manual review against external proof."""

    replay_lsn: str | None
    received_lsn: str | None
    receipts: int
    blockers: tuple[str, ...]


def _validate_ledger(receipt_ids: tuple[str, ...]) -> None:
    if (
        not isinstance(receipt_ids, tuple)
        or len(receipt_ids) > _MAX_RECEIPTS
        or any(not isinstance(r, str) or not _RUN_ID.fullmatch(r) for r in receipt_ids)
        or len(set(receipt_ids)) != len(receipt_ids)
    ):
        raise DurableError("INVALID_LEDGER")


def promotion_report(
    db: Database,
    *,
    writer_fenced: bool = False,
    dispatch_stopped: bool = False,
    receipt_ids: tuple[str, ...] | None = None,
    required_lsn: str | None = None,
) -> PromotionReport:
    """Compare a physical standby with the complete independent run ID ledger.

    Only attest verified fencing and quiescence. The caller must establish the
    cluster and timeline of the final primary WAL watermark independently.
    """
    blockers = []
    if writer_fenced is not True:
        blockers.append("FENCE_UNCONFIRMED")
    if dispatch_stopped is not True:
        blockers.append("DISPATCH_UNCONFIRMED")
    if required_lsn is None:
        blockers.append("WATERMARK_MISSING")
    elif (
        not isinstance(required_lsn, str)
        or not re.fullmatch("[0-9A-Fa-f]{1,8}/[0-9A-Fa-f]{1,8}", required_lsn)
        or int(required_lsn.replace("/", ""), 16) == 0
    ):
        raise DurableError("INVALID_LSN")
    if receipt_ids is None:
        blockers.append("LEDGER_MISSING")
    else:
        _validate_ledger(receipt_ids)

    with db._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ ONLY")
        cur.execute("SET LOCAL search_path = pg_catalog")
        cur.execute("SET LOCAL row_security = off")
        # Observe WAL before acquiring the subsequent receipt snapshot.
        cur.execute(
            """
            SELECT pg_is_in_recovery(), replay::text, received::text,
                   replay >= %s::pg_lsn AND replay >= received,
                   CASE WHEN pg_is_in_recovery() THEN pg_is_wal_replay_paused() END,
                   current_setting('fsync')='on'
                       AND current_setting('full_page_writes')='on'
            FROM (SELECT pg_last_wal_replay_lsn() replay,
                         pg_last_wal_receive_lsn() received) AS wal
            """,
            (required_lsn,),
        )
        standby, replay, received, caught_up, paused, durable = cur.fetchone()
        cur.execute(
            """
            WITH ledger AS (SELECT jsonb_array_elements_text(%s::jsonb) AS run_id)
            SELECT count(r.run_id), count(*) FILTER (
                       WHERE r.run_id IS NULL OR l.run_id IS NULL),
                   count(*) FILTER (WHERE r.state='needs_reconciliation'),
                   EXISTS (SELECT FROM maple_v1.tasks
                           WHERE state IN ('leased','uncertain')),
                   pg_is_in_recovery()
            FROM maple_v1.runs r FULL JOIN ledger l USING (run_id)
            """,
            (json.dumps(receipt_ids or ()),),
        )
        receipts, differences, unresolved, in_flight, recovering = cur.fetchone()
    if not standby or not recovering:
        blockers.append("NOT_STANDBY")
    elif paused is not False or caught_up is not True:
        blockers.append("REPLAY_UNCONFIRMED")
    if not durable:
        blockers.append("UNSAFE_DURABILITY")
    if receipt_ids is not None and differences:
        blockers.append("LEDGER_MISMATCH")
    if unresolved or in_flight:
        blockers.append("UNRESOLVED_WORK")
    return PromotionReport(replay, received, receipts, tuple(blockers))


@dataclass(frozen=True)
class RetentionReport:
    """Counts plus the first 100 eligible IDs for archive review only."""

    held: int
    candidate_count: int
    candidates: tuple[str, ...]


def retention_report(
    db: Database, workspace: str, *, keep_days: int
) -> RetentionReport:
    """Hold active, recent, incomplete and unresolved runs in one workspace."""
    if (
        not isinstance(workspace, str)
        or not re.fullmatch("[A-Za-z0-9_-]{1,100}", workspace)
        or type(keep_days) is not int
        or not 1 <= keep_days <= 36500
    ):
        raise DurableError("INVALID_RETENTION")
    with db._transaction() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("SET LOCAL search_path = pg_catalog")
        cur.execute("SET LOCAL row_security = off")
        cur.execute("SELECT maple_v1.allowed(%s,'operator')", (workspace,))
        if cur.fetchone()[0] is not True:
            raise DurableError("FORBIDDEN")
        cur.execute(
            """
            WITH scope AS (
                SELECT run_id, state, revision, created_at FROM maple_v1.runs
                WHERE workspace=%s AND maple_v1.allowed(%s,'operator')
            ), eligible AS (
                SELECT r.run_id FROM scope r JOIN maple_v1.events e USING (run_id)
                WHERE r.state IN ('succeeded','cancelled','failed')
                  AND EXISTS (SELECT FROM maple_v1.tasks t WHERE t.run_id=r.run_id)
                  AND NOT EXISTS (SELECT FROM maple_v1.tasks t WHERE t.run_id=r.run_id
                                  AND t.state NOT IN ('completed','cancelled','failed'))
                GROUP BY r.run_id, r.revision, r.created_at, r.state
                HAVING min(e.revision)=1 AND max(e.revision)=r.revision
                   AND count(e.occurred_at)=r.revision
                   AND isfinite(r.created_at) AND bool_and(isfinite(e.occurred_at))
                   AND bool_or(e.revision=1 AND e.kind='accepted')
                   AND bool_or(e.revision=r.revision AND
                        (e.kind=r.state OR (r.state='cancelled' AND e.kind='cancel')
                         OR (r.state='failed' AND e.kind='recovery_stopped')))
                   AND greatest(r.created_at,max(e.occurred_at))
                       < now() - %s::int * interval '24 hours'
            )
            SELECT (SELECT count(*) FROM scope), (SELECT count(*) FROM eligible),
                   ARRAY(SELECT run_id FROM eligible ORDER BY run_id LIMIT 100)
            """,
            (workspace, workspace, keep_days),
        )
        total, eligible, ids = cur.fetchone()
    return RetentionReport(total - eligible, eligible, tuple(ids))
