"""Schedule a private synthetic MAPLE pool batch from a trusted checkout."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from maple._http_contract import decode_object
from tools._studio_leases import Ledger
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
    execute: _Executor, job: dict, ledger: Ledger, owner: str, epoch: int, revision: int
) -> bool:
    ledger.authorize(owner, epoch, revision)
    try:
        return execute(job["host"], job["skill"], job["value"]) is True
    except OSError:
        return False


def supervise(
    ledger: Ledger,
    policy: dict,
    jobs: list[dict],
    healthy: list[str],
    execute: _Executor = _local,
) -> dict[str, int]:
    """Reserve each wave before invoking trusted, time-bounded executors."""
    requested = initial(policy, jobs)
    revision, saved = ledger.read()
    state = requested if saved is None else saved
    # Missing results mean the prior controller lost its in-flight wave.
    wave = advance(state, healthy, {})
    if saved is not None:
        original = [
            {k: j[k] for k in ("id", "tenant", "skill", "value")} for j in saved["jobs"]
        ]
        if saved["policy"] != policy or original != jobs:
            raise ValueError("Batch does not match this ledger")
    owner = secrets.token_hex(16)
    epoch = ledger.acquire(owner, _TTL)
    with ThreadPoolExecutor(max_workers=16) as pool:
        while True:
            revision = ledger.write(owner, epoch, revision, wave)
            active = [j for j in wave["jobs"] if j["status"] == "running"]
            if not active:
                return _summary(wave, revision)
            futures = {
                j["id"]: pool.submit(
                    _dispatch, execute, j, ledger, owner, epoch, revision
                )
                for j in active
            }
            results = {key: f.result() for key, f in futures.items()}
            if ledger.acquire(owner, _TTL) != epoch:
                raise RuntimeError("Lost controller lease")
            wave = advance(wave, healthy, results)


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
        "--status", action="store_true", help="Show counts from an existing batch"
    )
    mode.add_argument(
        "--drain",
        action="append",
        default=[],
        metavar="HOST",
        help="Exclude this logical host for the run (repeatable)",
    )
    args = parser.parse_args(argv)
    try:
        if args.status:
            if not args.ledger.is_file() or not args.ledger.stat().st_size:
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
