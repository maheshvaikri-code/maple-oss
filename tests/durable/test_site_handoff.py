"""Rehearse the site commands across a fenced PostgreSQL 17 promotion."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest

from maple.durable.db import Database
from maple.durable.readiness import promotion_report

pytestmark = pytest.mark.durable


def _invoke(
    db: Database, exercise: str, action: str, *arguments: str, error: str = ""
) -> dict[str, str]:
    assert db.unix_sock
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.site_workflow",
            action,
            "--exercise",
            exercise,
            "--client",
            "sender",
            "--worker",
            "runner",
            "--marker",
            "node_a",
            *arguments,
        ],
        env={
            "PATH": os.environ["PATH"],
            "MAPLE_PG_DATABASE": db.database,
            "MAPLE_PG_SOCKET": db.unix_sock,
            "MAPLE_PG_USER": "runner" if action == "work" else "sender",
        },
        capture_output=True,
        timeout=30,
    )
    if error:
        assert result.returncode != 0
        assert not result.stdout
        assert json.loads(result.stderr) == {"error": error}
        return {}
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    return dict(json.loads(result.stdout))


@pytest.mark.skipif(
    os.environ.get("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="requires a private PostgreSQL 17 pair",
)
def test_accepted_run_completes_on_promoted_peer() -> None:
    from tools.durable_replication_drill import _require_sync, _scalar, _seed
    from tools.durable_restore_drill import _PLAN, _command, _server

    exercise = uuid4().hex
    workspace = "site_" + exercise
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        primary, standby = Path(directory) / "primary", Path(directory) / "standby"
        _seed(primary, standby)
        with _server(primary) as source, _server(standby) as peer:
            _require_sync(source)
            source.grant("sender", workspace, "submitter")
            source.grant("runner", workspace, "worker", "site_echo@1")
            source.define(workspace, "site_echo", "1", _PLAN)
            receipt = _invoke(source, exercise, "submit")
            run = receipt["run_id"]
            _invoke(source, exercise, "verify", "--run-id", run, error="NOT_COMPLETE")
            target = _scalar(source, "SELECT pg_current_wal_flush_lsn()::text")
            _command("pg_ctl", "-D", str(primary), "-w", "-m", "fast", "stop")
            assert not (primary / "postmaster.pid").exists()
            _invoke(source, exercise, "verify", "--run-id", run, error="UNSAFE_SOCKET")
            for ledger, blockers in (((), ("LEDGER_MISMATCH",)), ((run,), ())):
                report = promotion_report(
                    peer,
                    writer_fenced=True,
                    dispatch_stopped=True,
                    required_lsn=target,
                    receipt_ids=ledger,
                )
                assert report.receipts == 1
                assert report.blockers == blockers
            _command("pg_ctl", "-D", str(standby), "-w", "promote")
            assert not _scalar(peer, "SELECT pg_is_in_recovery()")
            _invoke(peer, exercise, "work", "--task-id", receipt["task_id"])
            for step in ("verify", "replay", "verify"):
                assert _invoke(peer, exercise, step, "--run-id", run) == receipt
            assert _scalar(peer, "SELECT count(*) FROM maple_v1.runs") == 1
            assert _scalar(peer, "SELECT count(*) FROM maple_v1.tasks") == 1
