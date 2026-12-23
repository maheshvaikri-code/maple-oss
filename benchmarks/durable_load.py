"""Synthetic local PostgreSQL load, run as the schema owner after installation.

Set MAPLE_TEST_POSTGRES=1 and MAPLE_PG_* for an isolated Unix socket lab.
python -m benchmarks.durable_load --count 10000 --step-ms 0
python -m benchmarks.durable_load --seconds 86400 --workers 8 --rate 25

Count mode includes replay, rejected conflicts and simulated reply loss.
Timed mode paces unique submissions. Both retain a private SQLite ledger
and all PostgreSQL data. Allow disk space for the entire run before starting.
Timed runs at 25/s with 8 workers and 50 ms steps require p95 receipt
below 250 ms and p99 start below 2 s. Other profiles report latencies only.
Retries invalidate the single-attempt timing measurement.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sqlite3
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Iterable, Iterator
from uuid import uuid4

from maple.durable.db import Database, DurableError
from maple.durable.worker import DurableWorker

_STEPS = [[{"name": "echo", "policy": "pure"}]]


def _case(index: int, count: int) -> tuple[str, str]:
    slot = index % 10
    if slot in (1, 2):
        return str(index - slot), "duplicate" if slot == 1 else "conflict"
    if slot == 3 and index + 1 < count:
        return str(index), "lost"
    if slot == 4:
        return str(index - 1), "recover"
    return str(index), "new"


def _payload(key: str) -> str:
    return key.ljust(4094, ".")  # Two JSON quotes complete the 4 KiB.


def _ledger(conn: sqlite3.Connection) -> None:
    conn.execute("""CREATE TABLE receipts(
        key TEXT PRIMARY KEY, run TEXT UNIQUE NOT NULL, receipt REAL, start REAL)""")


def _audit(conn: sqlite3.Connection, rows: Iterable[tuple[object, ...]]) -> None:
    for key, run_id, state, output, delay in rows:
        if (
            state != "succeeded"
            or output != key
            or not isinstance(delay, (float, int))
            or not math.isfinite(delay)
            or delay < 0
        ):
            raise DurableError("BAD_OUTCOME")
        matched = conn.execute(
            "UPDATE receipts SET start=? WHERE key=? AND run=? AND start IS NULL",
            (delay, key, run_id),
        )
        if matched.rowcount != 1:
            raise DurableError("UNEXPECTED_RUN")
    if conn.execute("SELECT 1 FROM receipts WHERE start IS NULL LIMIT 1").fetchone():
        raise DurableError("MISSING_RUN")


def _rows(db: Database, workspace: str) -> Iterator[tuple[object, ...]]:
    # Stream the authority snapshot so a day-long soak fits in memory.
    with db._transaction() as cursor:
        cursor.execute(
            """
          DECLARE audit NO SCROLL CURSOR FOR
          SELECT submission_key, r.run_id,
                 CASE WHEN t.state='completed' AND t.generation=1 THEN r.state END,
                 t.output->>'key',
                 extract(epoch FROM t.started_at-t.available_at)::float8 * 1000
          FROM maple_v1.runs r LEFT JOIN maple_v1.tasks t ON t.run_id=r.run_id
          WHERE r.workspace=%s""",
            (workspace,),
        )
        cursor.execute("FETCH 2000 FROM audit")
        while batch := cursor.fetchall():
            yield from batch
            cursor.execute("FETCH 2000 FROM audit")


def _meets_targets(conn: sqlite3.Connection) -> bool:
    # Compare exact nearest ranks before rounding the displayed percentiles.
    total, receipts, starts = conn.execute(
        "SELECT count(*), sum(receipt < 250), sum(start < 2000) FROM receipts"
    ).fetchone()
    return bool(total and receipts * 100 >= total * 95 and starts * 100 >= total * 99)


def _quantiles(conn: sqlite3.Connection, column: str) -> dict[str, float]:
    if column not in ("receipt", "start"):
        raise ValueError(column)
    count = conn.execute("SELECT count(*) FROM receipts").fetchone()[0]
    return {
        f"p{p}": round(
            conn.execute(
                f"SELECT {column} FROM receipts ORDER BY {column} LIMIT 1 OFFSET ?",
                ((p * count - 1) // 100,),
            ).fetchone()[0],
            3,
        )
        for p in (50, 95, 99)
    }


def _check_reserve(directory: Path, reserve_gib: int) -> int:
    free = shutil.disk_usage(directory).free
    if free < reserve_gib * 1024**3:
        raise DurableError("DISK_RESERVE")
    return free


def _sample(db: Database, ws: str, calls: int, elapsed: float, free: int) -> None:
    with db._transaction() as cur:
        cur.execute(
            """SELECT count(*) FROM maple_v1.runs WHERE workspace=%s
               AND state NOT IN ('succeeded','failed','cancelled')""",
            (ws,),
        )
        active = cur.fetchone()[0]
        cur.execute("""SELECT count(*) FROM pg_stat_activity
               WHERE application_name='maple-durable'
               AND wait_event_type='Lock' AND datname=current_database()""")
        waiting = cur.fetchone()[0]
    print(
        json.dumps(
            dict(
                event="progress",
                workspace=ws,
                calls=calls,
                elapsed_seconds=round(elapsed, 3),
                active_runs=active,
                free_bytes=free,
                threads=threading.active_count(),
                lock_waiters=waiting,
            )
        ),
        flush=True,
    )


def _run(
    args: argparse.Namespace, conn: sqlite3.Connection, ws: str
) -> dict[str, object]:
    from maple.durable.client import DurableClient

    db = Database.from_env()
    if os.getenv("MAPLE_TEST_POSTGRES") != "1" or not db.unix_sock or db.host:
        raise DurableError("LOCAL_TEST_DATABASE_REQUIRED")
    directory = Path(db.unix_sock).parent
    _check_reserve(directory, args.reserve_gib)
    db.define(ws, "load", "1", _STEPS)
    db.grant(db.user, ws, "submitter")
    db.grant(db.user, ws, "worker", "load@1")
    client = DurableClient(db, ws)
    stop = Event()

    def echo(payload: str, prior: object, effect_key: str) -> dict[str, str]:
        sleep(args.step_ms / 1000)
        return {"key": payload.rstrip(".")}

    def consume(index: int) -> None:
        with DurableWorker(
            db, ws, f"node-{index}", "load", "1", {"echo": echo}
        ) as worker:
            while not stop.is_set():
                if not worker.run_once():
                    stop.wait(0.1)

    mix: Counter[str] = Counter()
    count = args.seconds * args.rate if args.seconds else args.count
    with ThreadPoolExecutor(args.workers) as pool:
        workers = [pool.submit(consume, i) for i in range(args.workers)]

        def check_workers() -> None:
            for job in workers:
                if job.done():
                    job.result()
                    raise DurableError("WORKER_STOPPED")

        try:
            begin = monotonic()
            next_sample = begin
            previous = None
            for i in range(count):
                check_workers()
                if (
                    args.progress_seconds or args.reserve_gib
                ) and monotonic() >= next_sample:
                    free = _check_reserve(directory, args.reserve_gib)
                    if args.progress_seconds:
                        _sample(db, ws, i, monotonic() - begin, free)
                    next_sample = monotonic() + (args.progress_seconds or 60)
                key, kind = _case(i, count)
                if args.seconds:
                    sleep(max(0, begin + i / args.rate - monotonic()))
                    if monotonic() >= begin + args.seconds:
                        break
                    key, kind = str(i), "new"
                mix[kind] += 1
                data = _payload("different" if kind == "conflict" else key)
                start = monotonic()
                try:
                    reply = client.submit(key, "load", "1", data, _STEPS)
                except DurableError as exc:
                    if kind == "conflict" and exc.code == "IDEMPOTENCY_CONFLICT":
                        continue
                    raise
                elapsed_ms = (monotonic() - start) * 1000
                run = reply["run_id"]
                if kind == "conflict":
                    raise DurableError("CONFLICT_ACCEPTED")
                if kind in ("duplicate", "recover"):
                    if reply != previous:
                        raise DurableError("REPLAY_MISMATCH")
                else:
                    previous = reply
                    conn.execute(
                        "INSERT INTO receipts VALUES (?,?,?,NULL)",
                        (key, run, elapsed_ms),
                    )
                if kind == "lost":
                    # Only the external observer keeps the receipt. Replay with
                    # a fresh client using solely the original request.
                    client = DurableClient(db, ws)
                if i % 100 == 0:
                    conn.commit()
            conn.commit()
            if args.seconds:
                sleep(max(0, begin + args.seconds - monotonic()))
            admitted = monotonic()
            expected = mix["new"] + mix["lost"]
            if not expected:
                raise DurableError("NO_SUBMISSIONS")
            while monotonic() < admitted + args.drain_seconds:
                check_workers()
                with db._transaction() as cur:
                    cur.execute(
                        """SELECT count(*) FROM maple_v1.runs
                        WHERE workspace=%s
                        AND state NOT IN ('succeeded','failed','cancelled')""",
                        (ws,),
                    )
                    if cur.fetchone()[0] == 0:
                        break
                sleep(0.2)
            else:
                raise DurableError("DRAIN_TIMEOUT")
            end = monotonic()
        finally:
            stop.set()
            for job in workers:
                job.result()
    _audit(conn, _rows(db, ws))
    if db.call("discover_agents", ws, "load@1", 1):
        raise DurableError("LEAKED_REGISTRATION")
    if conn.execute("SELECT count(*) FROM receipts").fetchone()[0] != expected:
        raise DurableError("LEDGER_COUNT_MISMATCH")
    conn.commit()
    return {
        "mix": dict(mix),
        "calls": sum(mix.values()),
        "succeeded": expected,
        "admission_seconds": round(admitted - begin, 3),
        "total_seconds": round(end - begin, 3),
        "submissions_per_second": round(sum(mix.values()) / (admitted - begin), 3),
        "runs_per_second": round(expected / (end - begin), 3),
        "receipt_ms": _quantiles(conn, "receipt"),
        "ready_to_start_ms": _quantiles(conn, "start"),
        "scheduled": count,
        "missed": count - sum(mix.values()),
    }


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--count", type=int, default=10000)
    mode.add_argument("--seconds", type=int)
    parser.add_argument("--rate", type=int, default=25)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--step-ms", type=int, default=50)
    parser.add_argument("--drain-seconds", type=int, default=300)
    parser.add_argument(
        "--progress-seconds",
        type=int,
        default=0,
        help="Emit JSONL progress at this interval, zero disables",
    )
    parser.add_argument(
        "--reserve-gib",
        type=int,
        default=0,
        help="Stop below this free space on the local socket volume",
    )
    args = parser.parse_args(argv)
    if not 0 <= args.progress_seconds <= 300 or args.reserve_gib < 0:
        parser.error("invalid progress interval or disk reserve")
    for name, limit in (
        ("count", 10000000),
        ("seconds", 86400),
        ("workers", 64),
        ("step_ms", 10000),
        ("rate", 1000),
        ("drain_seconds", 3600),
    ):
        value = getattr(args, name)
        minimum = 0 if name == "step_ms" else 1
        if value is not None and not minimum <= value <= limit:
            parser.error(f"invalid {name}, expected {minimum} to {limit}")
    ws = "load_" + uuid4().hex
    path = Path(tempfile.mkdtemp(prefix=ws)) / "ledger.sqlite"
    report: dict[str, object] = {
        "workspace": ws,
        "ledger": str(path),
        "settings": vars(args),
    }
    try:
        with closing(sqlite3.connect(path)) as conn:
            _ledger(conn)
            report.update(_run(args, conn, ws))
            if (
                args.seconds
                and (args.rate, args.workers, args.step_ms) == (25, 8, 50)
                and not _meets_targets(conn)
            ):
                report["error"] = "LATENCY_TARGET_MISSED"
    except DurableError as exc:
        report["error"] = exc.code
    except sqlite3.Error as exc:
        report["error"] = type(exc).__name__
    if report.get("missed"):
        report["error"] = "MISSED_SUBMISSIONS"
    print(json.dumps(report, sort_keys=True))
    return int("error" in report)


if __name__ == "__main__":
    raise SystemExit(_main())
