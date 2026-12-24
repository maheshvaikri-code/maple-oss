"""Run a bounded capacity sweep and a timer fairness probe in a fresh PG17 lab."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from time import sleep

from maple.durable import Database, DurableClient, DurableWorker
from tools.durable_restore_drill import _command, _server

_RATES = (25, 75, 110, 140, 170)
_DURATION = 12


def _fairness(db: Database) -> None:
    """Hold the oldest run locked, release it and check next-dispatch order."""
    plan = [[{"name": "echo", "policy": "pure", "delay_seconds": 1}]]
    db.define("fair", "timer", "1", plan)
    db.grant(db.user, "fair", "submitter")
    db.grant(db.user, "fair", "worker", "timer@1")
    client = DurableClient(db, "fair")
    order: list[int] = []

    def echo(payload: int, prior: object, key: str) -> int:
        order.append(payload)
        return payload

    with DurableWorker(
        db, "fair", "timer-worker", "timer", "1", {"echo": echo}
    ) as worker:
        first = client.submit("0", "timer", "1", 0, plan)
        if worker.run_once():
            raise RuntimeError("expected delayed dispatch to be ineligible")
        count = 24
        for i in range(1, count):
            client.submit(str(i), "timer", "1", i, plan)
        sleep(1)
        with db._transaction() as cur:
            cur.execute(
                "SELECT run_id FROM maple_v1.runs WHERE run_id=%s FOR UPDATE",
                (first["run_id"],),
            )
            if not cur.fetchone() or not worker.run_once() or order != [1]:
                raise RuntimeError("failed to skip locked oldest run")
        for _ in range(count - 1):
            if not worker.run_once():
                raise RuntimeError("missing timer")
        if worker.run_once() or order != [1, 0, *range(2, count)]:
            raise RuntimeError("unexpected dispatch order after release")
    with db._transaction() as cur:
        cur.execute("""SELECT count(*) FROM maple_v1.tasks t
            JOIN maple_v1.runs r USING(run_id) WHERE r.workspace='fair'
            AND t.started_at>=t.available_at AND t.state='completed'
            AND t.output=r.payload AND t.generation=1 AND r.state='succeeded'""")
        if cur.fetchone()[0] != count:
            raise RuntimeError("early timer, retry or incorrect completion")
    print(json.dumps({"timer_order": order, "validated": count}), flush=True)


def _trial(db: Database, root: Path, rate: int, trial: int) -> None:
    env = {
        "PATH": os.environ["PATH"],
        "TMPDIR": str(root),
        "MAPLE_TEST_POSTGRES": "1",
        "MAPLE_PG_USER": db.user,
        "MAPLE_PG_SOCKET": str(db.unix_sock),
        "MAPLE_PG_DATABASE": db.database,
    }
    path = root / f"{trial}-{rate}.jsonl"
    with path.open("x") as file:
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "benchmarks.durable_load",
                "--workers",
                "8",
                "--step-ms",
                "50",
                "--seconds",
                str(_DURATION),
                "--rate",
                str(rate),
                "--progress-seconds",
                "2",
                "--reserve-gib",
                "40",
                "--drain-seconds",
                "60",
            ],
            env=env,
            timeout=100,
            stdout=file,
        )
    *samples, report = map(json.loads, path.read_text().splitlines())
    if run.returncode and report.get("error") != "MISSED_SUBMISSIONS":
        raise RuntimeError(f"failed workload, inspect {path}")
    if (
        report["calls"] != report["succeeded"]
        or report["scheduled"] != report["calls"] + report["missed"]
    ):
        raise RuntimeError("accounting mismatch")
    with db._transaction() as cur:
        cur.execute(
            """SELECT t.agent_id,count(*),min(t.generation),max(t.generation)
            FROM maple_v1.tasks t JOIN maple_v1.runs r USING(run_id)
            WHERE r.workspace=%s GROUP BY t.agent_id ORDER BY t.agent_id""",
            (report["workspace"],),
        )
        rows = cur.fetchall()
    if sum(row[1] for row in rows) != report["succeeded"] or any(
        row[2] != 1 or row[3] != 1 for row in rows
    ):
        raise RuntimeError("unexpected attempt count")
    passed = (
        not report["missed"]
        and report["receipt_ms"]["p95"] < 250
        and report["ready_to_start_ms"]["p99"] < 2000
    )
    print(
        json.dumps(
            dict(
                trial=trial,
                rate=rate,
                submitted=report["calls"],
                missed=report["missed"],
                peak_sampled_active=max(s["active_runs"] for s in samples),
                per_worker=[row[1] for row in rows],
                receipt_ms=report["receipt_ms"],
                start_ms=report["ready_to_start_ms"],
                drain_seconds=round(
                    report["total_seconds"] - report["admission_seconds"], 3
                ),
                throughput=report["runs_per_second"],
                within_target=passed,
            )
        ),
        flush=True,
    )
    if rate == 25 and not passed:
        raise RuntimeError("reference gate failed")


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="maple-saturation-", dir="/tmp"))
    print(f"private saturation lab retained at {root}", flush=True)
    data = root / "data"
    _command(
        "initdb",
        "-D",
        str(data),
        "-U",
        "owner",
        "--auth-local=trust",
        "--auth-host=reject",
        "-E",
        "UTF8",
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    if (data / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("PostgreSQL 17 required")
    with _server(data) as db:
        db.install()
        with db._transaction() as cur:
            cur.execute("""SELECT current_setting('server_version'),
                       pg_database_size(current_database()),
                       current_setting('fsync'),current_setting('synchronous_commit'),
                       current_setting('full_page_writes'),
                       current_setting('listen_addresses')""")
            version, size, *settings = cur.fetchone()
            if settings != ["on", "on", "on", ""]:
                raise RuntimeError("unsafe server configuration")
            print(version, size, settings, flush=True)
        _fairness(db)
        for trial, rates in enumerate((_RATES, _RATES[::-1]), 1):
            for rate in rates:
                _trial(db, root, rate, trial)
    print("server stopped")


if __name__ == "__main__":
    main()
