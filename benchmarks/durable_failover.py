"""Exercise real PostgreSQL lease expiry in an isolated local lab."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from dataclasses import dataclass, replace
from multiprocessing import get_context
from multiprocessing.pool import Pool
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry
from maple.durable.worker import DurableWorker
from tools.durable_partition_drill import _isolate
from tools.durable_restore_drill import _command, _server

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


def _wait_for(path: Path, deadline: float) -> None:
    while not path.exists():
        if monotonic() >= deadline:
            raise DurableError("PARTITION_TIMEOUT")
        sleep(0.02)


@dataclass(frozen=True)
class _Partition:
    endpoint: Path
    old: Database
    peer: Database
    started: Path
    restored: Path
    single: bool = False

    def cut(
        self, ws: str, token: str, keys: list[str], deadline: float
    ) -> tuple[float, float]:
        # Inject refusal only on the lost owner's path. The first replacement
        # must enter its handler while the old endpoint is still unavailable.
        with _isolate(self.endpoint):
            start = monotonic()
            sleep(_LEASE_SECONDS / 3)  # First scheduled renewal interval.
            for key in keys:
                try:
                    self.old.call(
                        "renew_task", ws, "lost", token, key, 1, _LEASE_SECONDS
                    )
                except DurableError as exc:
                    if exc.code != "DATABASE_UNAVAILABLE":
                        raise
                else:
                    raise DurableError("ISOLATION_FAILED")
            _wait_for(self.started, deadline)
            sleep(max(0.0, start + _LEASE_SECONDS + 0.1 - monotonic()))
            isolated = monotonic() - start
        if self.single:
            # The injected refusal socket remains on disk. Preserve it under
            # the trial ID so the next cut can bind a fresh one.
            self.endpoint.with_name("offline").rename(
                self.started.with_suffix(".fault")
            )
        self.restored.touch()
        return start, isolated


def _recover(
    ws: str, token: str, quota: int, deadline: float, partition: _Partition | None
) -> tuple[int, list[tuple[str, float]]]:
    db = partition.peer if partition else _local_db()
    old = partition.old if partition else db
    starts: list[tuple[str, float]] = []
    pid = os.getpid()

    def echo(payload: str, prior: object, key: str) -> str:
        started = monotonic()
        if partition:
            partition.started.touch()
            _wait_for(partition.restored, deadline)
        # Reconnect with the original credentials while generation two is live.
        fence = (ws, "lost", token, key, 1)
        _reject_stale(old, "renew_task", *fence, _LEASE_SECONDS)
        _reject_stale(old, "finish_task", *fence, "success", '"late"')
        starts.append((key, started))
        return key

    with DurableWorker(db, ws, f"worker-{pid}", "probe", "1", {"echo": echo}) as worker:
        while len(starts) < quota:
            if partition and partition.single and partition.started.exists():
                break  # Another contender won this trial.
            if monotonic() >= deadline:
                raise DurableError("RECOVERY_TIMEOUT")
            before = len(starts)
            if not worker.run_once():
                sleep(0.1)
            elif len(starts) == before:
                # DurableWorker converts handler exceptions to a failed attempt.
                raise DurableError("STALE_PROBE_FAILED")
    return pid, starts


def _batch(
    workers: int,
    pool: Pool,
    lab: tuple[Database, Path] | None = None,
    single: bool = False,
) -> tuple[list[float], float]:
    count = 1 if single else _TRIALS
    db = lab[0] if lab else _local_db()
    ws = "failover_" + uuid4().hex
    db.grant(db.user, ws, "submitter")
    partition = None
    old = db
    if lab:
        root = lab[1]
        endpoint = root / ".s.PGSQL.5432"
        old = replace(db, user="first", unix_sock=str(endpoint))
        partition = _Partition(
            endpoint,
            old,
            replace(db, user="second"),
            root / f"{ws}.started",
            root / f"{ws}.restored",
            single,
        )
        db.grant("second", ws, "worker", "probe@1")
    db.grant(old.user, ws, "worker", "probe@1")
    db.define(ws, "probe", "1", _STEPS)
    client = DurableClient(db, ws)
    runs = {
        str(i): client.submit(str(i), "probe", "1", str(i), _STEPS)["run_id"]
        for i in range(count)
    }
    registry = Registry(old, ws)
    token = registry.register("lost", ["probe@1"], ttl=120)
    lost: dict[str, float] = {}
    earliest: dict[str, float] = {}
    deadline = monotonic() + _TIMEOUT_SECONDS
    try:
        by_task: dict[str, str] = {}
        for _ in runs:
            requested = monotonic()
            claim = old.call(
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
        if partition:
            # Positive control for every fence. Renewal resets the lease clock.
            for key in lost:
                earliest[key] = monotonic() + _LEASE_SECONDS
                old.call("renew_task", ws, "lost", token, key, 1, _LEASE_SECONDS)
        quota, extra = divmod(count, workers)
        jobs = [
            (ws, token, 1 if single else quota + (i < extra), deadline, partition)
            for i in range(workers)
        ]
        duration = 0.0
        result = pool.starmap_async(_recover, jobs, chunksize=1)
        if partition:
            cut, duration = partition.cut(ws, token, list(lost), deadline)
            if duration <= _LEASE_SECONDS:
                raise DurableError("PARTITION_TOO_SHORT")
            lost = dict.fromkeys(lost, cut)
        batches = result.get(timeout=max(0, deadline - monotonic()))
    finally:
        registry.withdraw("lost", token)

    starts = {key: stamp for _, batch in batches for key, stamp in batch}
    if len({pid for pid, _ in batches}) != workers:
        raise DurableError("MISSING_WORKER")
    if sum(len(batch) for _, batch in batches) != count or starts.keys() != lost.keys():
        raise DurableError("RECOVERY_MISMATCH")
    for key, rid in by_task.items():
        if starts[key] < max(earliest[key], lost[key]):
            raise DurableError("PREMATURE_REASSIGNMENT")
        if client.result(rid) != {"echo": key}:
            raise DurableError("RESULT_MISMATCH")
    elapsed = sorted(starts[key] - stamp for key, stamp in lost.items())
    isolation = {}
    if partition:
        isolation = dict(
            isolated_renewals_denied=count, isolated_seconds=round(duration, 6)
        )
    report = dict(
        workspace=ws,
        workers=workers,
        stale_renewals_denied=count,
        stale_completions_denied=count,
        recovery_ms=[round(s * 1000, 3) for s in elapsed],
        **isolation,
    )
    if single:
        print(json.dumps(report), flush=True)
    else:
        _summary(report, elapsed)
    return elapsed, duration


def _summary(report: dict[str, object], elapsed: list[float]) -> None:
    if len(elapsed) != _TRIALS:
        raise DurableError("RECOVERY_MISMATCH")
    p99 = sorted(elapsed)[(99 * _TRIALS - 1) // 100]
    print(json.dumps(dict(report, p99_seconds=round(p99, 6))), flush=True)
    if p99 > _BUDGET_SECONDS:
        raise DurableError("RECOVERY_BUDGET_EXCEEDED")


def _run(workers: int) -> None:
    # Refuse non-lab endpoints before spawning any workers.
    _local_db()
    with get_context("spawn").Pool(workers) as pool:
        _batch(workers, pool)


def _run_partition(count: int, independent: bool = False) -> None:
    # Each cut retains its fault socket and diagnostic files for inspection.
    root = Path(tempfile.mkdtemp(prefix="maple-failover-", dir="/tmp"))
    print(json.dumps({"retained_lab": str(root)}), flush=True)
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
        f"unix_socket_directories=.,{root}",
        "-c",
        "port=5432",
    )
    if (data / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("use PostgreSQL 17")
    with _server(data) as owner:
        owner.install()
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE first LOGIN")
            cur.execute("CREATE ROLE second LOGIN")
        lab = owner, root
        with get_context("spawn").Pool(count) as pool:
            if not independent:
                _batch(count, pool, lab)
                return
            samples, cuts = [], []
            for _ in range(_TRIALS):
                times, duration = _batch(count, pool, lab, single=True)
                samples.extend(times)
                cuts.append(duration)
        _summary(
            dict(
                workers=count,
                independent_cuts=len(cuts),
                shortest_isolation_seconds=round(min(cuts), 6),
            ),
            samples,
        )


def _main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--partition",
        action="store_true",
        help="Create a private PostgreSQL 17 lab and cut the old owner's socket",
    )
    mode.add_argument(
        "--independent",
        type=int,
        choices=(2, 8),
        metavar="{2,8}",
        help="Run 100 sequential socket cuts with this many contenders",
    )
    args = parser.parse_args(argv)
    if args.independent:
        _run_partition(args.independent, independent=True)
        return
    run = _run_partition if args.partition else _run
    for count in (2, 8):
        run(count)


if __name__ == "__main__":
    _main()
