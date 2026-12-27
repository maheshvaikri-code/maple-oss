"""Schedule a private synthetic MAPLE pool batch from a trusted checkout."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep
from typing import Callable

from maple._http_contract import decode_object
from tools._studio_leases import Busy, Ledger
from tools._studio_pg_scheduler import Paused, PgLedger
from tools._studio_placement import advance, initial
from tools._studio_slot import run_slot

_LIMIT = 65536
_TTL = 60
_Executor = Callable[[str, str, int], bool]


def _local(host: str, skill: str, value: int) -> bool:
    return run_slot(skill, value)


def _summary(state: dict, revision: int) -> dict[str, int]:
    counts = Counter(j["status"] for j in state["jobs"])
    return dict(
        revision=revision,
        quarantined=len(state["quarantine"]),
        **{key: counts[key] for key in ("queued", "running", "done", "failed")},
    )


def _dispatch(
    execute: _Executor,
    job: dict,
    ledger: Ledger | PgLedger,
    owner: str,
    epoch: int,
    revision: int,
) -> bool | None:
    try:
        ledger.authorize(owner, epoch, revision)
    except Paused:
        return None
    try:
        return execute(job["host"], job["skill"], job["value"]) is True
    except OSError:
        return False


def _defer(job: dict) -> None:
    # Only a reservation that never crossed admission can regain its attempt.
    job.update(status="queued", host=None, attempt=job["attempt"] - 1)


def supervise(
    ledger: Ledger | PgLedger,
    policy: dict,
    jobs: list[dict],
    healthy: list[str],
    execute: _Executor = _local,
    *,
    standby: bool = False,
) -> dict[str, int]:
    """Reserve each wave before invoking trusted, time-bounded executors."""
    requested = initial(policy, jobs)
    owner = secrets.token_hex(16)
    waits = 65 if standby else 0
    while True:
        revision, saved = ledger.read()
        state = requested if saved is None else saved
        # Missing results mean the prior controller lost its in-flight wave.
        wave = advance(state, healthy, {})
        if saved is not None:
            original = [
                {k: j[k] for k in ("id", "tenant", "skill", "value")}
                for j in saved["jobs"]
            ]
            if saved["policy"] != policy or original != jobs:
                raise ValueError("Batch does not match this ledger")
        if standby:
            if saved is None:
                raise ValueError("Expected an existing reservation")
            report = _summary(saved, revision)
            if not report["running"]:
                return report
        try:
            epoch = ledger.acquire(owner, _TTL)
            break
        except Busy:
            if not waits:
                raise
            waits -= 1
            sleep(1)
    with ThreadPoolExecutor(max_workers=16) as pool:
        while True:
            try:
                revision = ledger.write(owner, epoch, revision, wave)
            except Paused:
                # Settle completed work even if the next reservation was refused.
                for job in wave["jobs"]:
                    if job["status"] == "running":
                        _defer(job)
                revision = ledger.write(owner, epoch, revision, wave)
                return _summary(wave, revision)
            active = [j for j in wave["jobs"] if j["status"] == "running"]
            if not active:
                return _summary(wave, revision)
            futures = {
                j["id"]: pool.submit(
                    _dispatch, execute, j, ledger, owner, epoch, revision
                )
                for j in active
            }
            results = {}
            for job in active:
                outcome = futures[job["id"]].result()
                if outcome is None:
                    _defer(job)
                else:
                    results[job["id"]] = outcome
            if ledger.acquire(owner, _TTL) != epoch:
                raise RuntimeError("Lost controller lease")
            wave = advance(
                wave, healthy if len(results) == len(active) else [], results
            )


def main(argv: list[str] | None = None, data: bytes | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a local synthetic batch from JSON on stdin. Use a private directory (0700).",
        allow_abbrev=False,
    )
    parser.add_argument(
        "ledger", type=Path, help="Dedicated local state file for one batch"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--standby",
        action="store_true",
        help="Follow an existing local reservation and take over on expiry",
    )
    mode.add_argument(
        "--status", action="store_true", help="Show counts from an existing batch"
    )
    parser.add_argument(
        "--drain",
        action="append",
        default=[],
        metavar="HOST",
        help="Exclude this logical host for the run (repeatable)",
    )
    args = parser.parse_args(argv)
    try:
        if (args.status or args.standby) and (
            not args.ledger.is_file() or not args.ledger.stat().st_size
        ):
            raise ValueError
        if args.status:
            if args.drain:
                raise ValueError
            revision, state = Ledger(args.ledger).read()
            if state is None:
                raise ValueError
            advance(state, [], {})
            report = _summary(state, revision)
        else:
            raw = sys.stdin.buffer.read(_LIMIT + 1) if data is None else data
            if len(raw) > _LIMIT:
                raise ValueError
            body = decode_object(raw, max_depth=5)
            if body.keys() != {"policy", "jobs"}:
                raise ValueError
            policy, jobs = body["policy"], body["jobs"]
            initial(policy, jobs)
            hosts = policy["hosts"]
            if (
                len(set(args.drain)) != len(args.drain)
                or not set(args.drain) <= hosts.keys()
            ):
                raise ValueError
            report = supervise(
                Ledger(args.ledger),
                policy,
                jobs,
                sorted(hosts.keys() - set(args.drain)),
                standby=args.standby,
            )
        print(json.dumps(report, sort_keys=True))
        return int(not args.status and bool(report["queued"] or report["failed"]))
    except (ValueError, OSError):
        print(
            "Check the batch JSON, host names and dedicated private ledger path.",
            file=sys.stderr,
        )
        return 2
    except RuntimeError:
        print(
            "Scheduling stopped. Inspect ledger health, clock and leadership before retrying.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
