"""Exercise real PostgreSQL lease expiry in an isolated local lab."""

from __future__ import annotations

import json
import os
from multiprocessing import get_context
from time import monotonic, sleep
from uuid import uuid4

from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry
from maple.durable.worker import DurableWorker

_TRIALS = 100
_LEASE_SECONDS = 15
_BUDGET_SECONDS = 30
_TIMEOUT_SECONDS = 60
_STEPS = [[{"name": "echo", "policy": "keyed"}]]


def _local_db() -> Database:
    db = Database.from_env()
    if os.getenv("MAPLE_TEST_POSTGRES") != "1" or not db.unix_sock or db.host:
        raise DurableError("LOCAL_TEST_DATABASE_REQUIRED")
    return db


def _reject_stale(db: Database, operation: str, *args: object) -> None:
    try:
        db.call(operation, *args)
    except DurableError as exc:
        if exc.code != "STALE_LEASE":
            raise
    else:
        raise DurableError("STALE_WRITE_ACCEPTED")


def _recover(
    ws: str, token: str, quota: int, deadline: float
) -> tuple[int, list[tuple[str, float]]]:
    db = _local_db()
    starts: list[tuple[str, float]] = []
    pid = os.getpid()

    def echo(payload: str, prior: object, key: str) -> str:
        started = monotonic()
        # Reconnect with the original credentials while generation two is live.
        fence = (ws, "lost", token, key, 1)
        _reject_stale(db, "renew_task", *fence, _LEASE_SECONDS)
        _reject_stale(db, "finish_task", *fence, "success", '"late"')
        starts.append((key, started))
        return key

    with DurableWorker(db, ws, f"worker-{pid}", "probe", "1", {"echo": echo}) as worker:
        while len(starts) < quota:
            if monotonic() >= deadline:
                raise DurableError("RECOVERY_TIMEOUT")
            before = len(starts)
            if not worker.run_once():
                sleep(0.1)
            elif len(starts) == before:
                # DurableWorker converts handler exceptions to a failed attempt.
                raise DurableError("STALE_PROBE_FAILED")
    return pid, starts


def _run(workers: int) -> None:
    db = _local_db()
    ws = "failover_" + uuid4().hex
    db.grant(db.user, ws, "submitter")
    db.grant(db.user, ws, "worker", "probe@1")
    db.define(ws, "probe", "1", _STEPS)
    client = DurableClient(db, ws)
    runs = {
        str(i): client.submit(str(i), "probe", "1", str(i), _STEPS)["run_id"]
        for i in range(_TRIALS)
    }
    registry = Registry(db, ws)
    token = registry.register("lost", ["probe@1"], ttl=120)
    lost: dict[str, float] = {}
    earliest: dict[str, float] = {}
    deadline = monotonic() + _TIMEOUT_SECONDS
    try:
        by_task: dict[str, str] = {}
        for _ in runs:
            requested = monotonic()
            claim = db.call(
                "claim_task", ws, "lost", token, "probe@1", _LEASE_SECONDS, '["echo"]'
            )
            if (
                not claim
                or claim["generation"] != 1
                or claim["effect_key"] != claim["task_id"]
            ):
                raise DurableError("INVALID_INITIAL_CLAIM")
            lost[claim["task_id"]] = monotonic()
            earliest[claim["task_id"]] = requested + _LEASE_SECONDS
            by_task[claim["task_id"]] = runs[claim["payload"]]
        quota, extra = divmod(_TRIALS, workers)
        jobs = [(ws, token, quota + (i < extra), deadline) for i in range(workers)]
        with get_context("spawn").Pool(workers) as pool:
            batches = pool.starmap_async(_recover, jobs, chunksize=1).get(
                timeout=max(0, deadline - monotonic())
            )
    finally:
        registry.withdraw("lost", token)

    starts = {key: stamp for _, batch in batches for key, stamp in batch}
    if len({pid for pid, _ in batches}) != workers:
        raise DurableError("MISSING_WORKER")
    if len(starts) != _TRIALS or starts.keys() != lost.keys():
        raise DurableError("RECOVERY_MISMATCH")
    for key, rid in by_task.items():
        if starts[key] < earliest[key]:
            raise DurableError("PREMATURE_REASSIGNMENT")
        if client.result(rid) != {"echo": key}:
            raise DurableError("RESULT_MISMATCH")
    elapsed = sorted(starts[key] - stamp for key, stamp in lost.items())
    p99 = elapsed[(99 * _TRIALS - 1) // 100]
    print(
        json.dumps(
            dict(
                workspace=ws,
                workers=workers,
                stale_renewals_denied=len(starts),
                stale_completions_denied=len(starts),
                p99_seconds=round(p99, 6),
                recovery_ms=[round(s * 1000, 3) for s in elapsed],
            )
        ),
        flush=True,
    )
    if p99 > _BUDGET_SECONDS:
        raise DurableError("RECOVERY_BUDGET_EXCEEDED")


if __name__ == "__main__":
    for count in (2, 8):
        _run(count)
