"""One local worker serving a synthetic 4 KiB request per minute for 24 hours.

Use the schema owner in a private, preinstalled MAPLE_TEST_POSTGRES=1 lab.
Run python -m benchmarks.durable_soak > soak.jsonl and keep the host awake.
A smoke run uses --samples 2 --interval-seconds 1. All lab rows are retained.
Use durable_load for throughput testing. This profile exercises idle renewal.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from time import monotonic, sleep
from uuid import uuid4

from maple.durable.client import DurableClient
from maple.durable.db import DurableError
from maple.durable.registry import Registry
from maple.durable.worker import DurableWorker

from .durable_failover import _local_db
from .durable_load import _STEPS, _audit, _ledger, _payload, _rows


def _wait_until(deadline: float) -> None:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise DurableError("MISSED_DEADLINE")
    sleep(remaining)


def _echo(payload: str, prior: object, key: str) -> dict[str, str]:
    sleep(0.05)
    return {"key": payload.rstrip(".")}


def _emit(event: str, workspace: str, **fields: object) -> None:
    print(
        json.dumps(dict(event=event, workspace=workspace, profile="light", **fields)),
        flush=True,
    )


def _run(workspace: str, samples: int, interval: int) -> None:
    db = _local_db()
    db.grant(db.user, workspace, "submitter")
    db.grant(db.user, workspace, "worker", "probe@1")
    db.define(workspace, "probe", "1", _STEPS)
    client = DurableClient(db, workspace)
    worker = DurableWorker(db, workspace, "soak", "probe", "1", {"echo": _echo})
    _emit("start", workspace, samples=samples, interval_seconds=interval)
    with closing(sqlite3.connect(":memory:")) as ledger:
        _ledger(ledger)
        with worker:
            start = monotonic()
            for i in range(samples):
                key = str(i)
                before = monotonic()
                rid = client.submit(key, "probe", "1", _payload(key), _STEPS)["run_id"]
                receipt_ms = (monotonic() - before) * 1000
                ledger.execute(
                    "INSERT INTO receipts VALUES (?,?,?,NULL)", (key, rid, receipt_ms)
                )
                if not worker.run_once() or client.result(rid) != {
                    "echo": {"key": key}
                }:
                    raise DurableError("BAD_OUTCOME")
                _emit(
                    "progress",
                    workspace,
                    verified=i + 1,
                    run_id=rid,
                    receipt_ms=round(receipt_ms, 3),
                    elapsed_seconds=round(monotonic() - start, 3),
                )
                _wait_until(start + (i + 1) * interval)
        # Each run has one step. The independent audit rejects extra, missing,
        # leased or unfinished tasks, lost receipts and mismatched outputs.
        _audit(ledger, _rows(db, workspace))
        if Registry(db, workspace).discover("probe@1"):
            raise DurableError("LEAKED_REGISTRATION")
        _emit(
            "complete",
            workspace,
            verified=samples,
            elapsed_seconds=round(monotonic() - start, 3),
        )


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--samples", type=int, default=1440, help="1 to 1440 (default 1440)"
    )
    parser.add_argument(
        "--interval-seconds", type=int, default=60, help="1 to 60 (default 60)"
    )
    args = parser.parse_args(argv)
    if not (1 <= args.samples <= 1440 and 1 <= args.interval_seconds <= 60):
        parser.error("Use 1 to 1440 samples with a 1 to 60 second interval.")
    workspace = "soak_" + uuid4().hex
    try:
        _run(workspace, args.samples, args.interval_seconds)
    except DurableError as exc:
        _emit("failed", workspace, error=exc.code)
        return 1
    except sqlite3.Error:
        _emit("failed", workspace, error="LEDGER_FAILURE")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
