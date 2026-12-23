"""Read-only disaster recovery and retention checks."""

from __future__ import annotations

import os
import tempfile
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.readiness import promotion_report, retention_report


@pytest.mark.parametrize("days", [0, -1, True, 36501])
def test_reject_unsafe_windows_before_connecting(days: int) -> None:
    with pytest.raises(DurableError, match="INVALID_RETENTION"):
        retention_report(Database("", ""), "lab", keep_days=days)


@pytest.mark.parametrize("lsn", ["0/0", "0/0000", "unknown", "0/1; SELECT 1"])
def test_invalid_watermark_rejected(lsn: str) -> None:
    with pytest.raises(DurableError, match="INVALID_LSN"):
        promotion_report(Database("", ""), required_lsn=lsn)


def test_duplicate_receipts_rejected() -> None:
    rid = str(uuid4())
    with pytest.raises(DurableError, match="INVALID_LEDGER"):
        promotion_report(Database("", ""), receipt_ids=(rid, rid))


@pytest.mark.durable
def test_primary_and_incomplete_evidence_block(durable_db: Database) -> None:
    report = promotion_report(durable_db)
    assert {
        "NOT_STANDBY",
        "FENCE_UNCONFIRMED",
        "DISPATCH_UNCONFIRMED",
        "LEDGER_MISSING",
        "WATERMARK_MISSING",
    } <= set(report.blockers)
    report = promotion_report(
        durable_db,
        writer_fenced=True,
        dispatch_stopped=True,
        receipt_ids=(str(uuid4()),),
        required_lsn="0/1",
    )
    assert {"NOT_STANDBY", "LEDGER_MISMATCH"} <= set(report.blockers)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        promotion_report(replace(durable_db, user="maple_test_worker"))


@pytest.mark.durable
def test_retention_requires_terminal_history_and_closed_tasks(
    durable_db: Database,
) -> None:
    db = durable_db
    ws = "retention-" + uuid4().hex
    db.grant(db.user, ws, "operator")
    db.grant(db.user, ws, "submitter")
    steps = [[{"name": "echo", "policy": "pure"}]]
    db.define(ws, "echo", "1", steps)
    client = DurableClient(db, ws)
    ids = [
        client.submit(str(i), "echo", "1", "private", steps)["run_id"] for i in range(6)
    ]
    old, recent, active, uncertain, incomplete, missing_time = ids
    for rid in (old, recent, uncertain, incomplete, missing_time):
        client.cancel(rid, client.status(rid)["revision"], "private")
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.runs SET created_at=now()-interval '50 days' "
            "WHERE workspace=%s",
            (ws,),
        )
        cur.execute(
            "UPDATE maple_v1.events SET occurred_at=now()-interval '40 days' "
            "WHERE run_id IN (SELECT run_id FROM maple_v1.runs WHERE workspace=%s)"
            " AND NOT (run_id=%s AND kind='cancel')",
            (ws, recent),
        )
        cur.execute(
            "UPDATE maple_v1.tasks SET state='uncertain' WHERE run_id=%s",
            (uncertain,),
        )
        cur.execute(
            "UPDATE maple_v1.runs SET revision=revision+1 WHERE run_id=%s",
            (incomplete,),
        )
        cur.execute(
            "UPDATE maple_v1.events SET occurred_at=NULL "
            "WHERE run_id=%s AND revision=1",
            (missing_time,),
        )
    before = {rid: client.history(rid) for rid in ids}
    report = retention_report(db, ws, keep_days=30)
    assert report.candidates == (old,)
    assert report.held == 5
    assert report.candidate_count == 1
    assert "private" not in repr(report)
    assert retention_report(db, ws, keep_days=45).held == 6
    assert "UNRESOLVED_WORK" in promotion_report(db).blockers
    assert before == {rid: client.history(rid) for rid in ids}
    assert client.status(active)["state"] == "queued"
    assert client.submit("0", "echo", "1", "private", steps)["run_id"] == old
    with pytest.raises(DurableError, match="FORBIDDEN"):
        retention_report(db, ws + "-other", keep_days=30)


@pytest.mark.durable
@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="set MAPLE_TEST_HARNESS_DRILL=1 with private PostgreSQL 17 tools",
)
def test_standby_requires_fence_replay_and_exact_ledger() -> None:
    from tools.durable_replication_drill import _require_sync, _scalar, _seed
    from tools.durable_restore_drill import _PLAN, _client, _command, _server

    root = Path(tempfile.mkdtemp(prefix="maple-readiness-pair-", dir="/tmp"))
    primary, standby = root / "primary", root / "standby"
    _seed(primary, standby)
    with _server(primary) as source, _server(standby) as peer:
        _require_sync(source)
        receipt = _client(source).submit("one", "echo", "1", "synthetic", _PLAN)
        target = _scalar(source, "SELECT pg_current_wal_flush_lsn()::text")
        _command("pg_ctl", "-w", "-D", str(primary), "-m", "fast", "stop")
        ids = (receipt["run_id"],)
        for ledger, lsn, fenced, expected in (
            (ids, target, False, ("FENCE_UNCONFIRMED",)),
            ((), target, True, ("LEDGER_MISMATCH",)),
            ((str(uuid4()),), target, True, ("LEDGER_MISMATCH",)),
            (ids, "7FFFFFFF/FFFFFFFF", True, ("REPLAY_UNCONFIRMED",)),
            (ids, target, True, ()),
        ):
            report = promotion_report(
                peer,
                writer_fenced=fenced,
                dispatch_stopped=True,
                required_lsn=lsn,
                receipt_ids=ledger,
            )
            assert report.blockers == expected
            assert report.receipts == 1
        assert _scalar(peer, "SELECT pg_is_in_recovery()")
