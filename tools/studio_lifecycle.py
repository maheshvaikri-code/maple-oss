"""Serve a private PostgreSQL-backed pool of repeatable MAPLE tasks."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic

from maple._http_contract import decode_object
from maple.durable import Database, DurableError
from tools._studio_control_store import _private
from tools._studio_leases import Busy
from tools._studio_lifecycle import Life
from tools._studio_pg_scheduler import Paused
from tools._studio_residents import Residents

_TTL = 20
_LIMIT = 65536


def serve(
    life: Life, token: str, directory: Path | None, stop: Event, seconds: int = 0
) -> dict[str, int]:
    """Follow a live leader, take over on expiry and drain on local stop."""
    if type(seconds) is not int or not 0 <= seconds <= 86400:
        raise ValueError("Invalid service duration")
    hosts = list(life.policy()["hosts"])
    owner = secrets.token_hex(16)
    deadline = monotonic() + seconds if seconds else float("inf")
    epoch = None
    pool = Residents(hosts, directory)

    def dispatch(term: int, task: dict) -> None:
        if stop.is_set():
            life.defer(owner, term, task)
            return
        try:
            life.authorize(owner, term, task)
        except Paused:
            life.defer(owner, term, task)
            return
        ok = pool(task["host"], task["skill"], task["value"])
        life.finish(owner, term, task, ok)

    with pool, ThreadPoolExecutor(max_workers=len(hosts)) as group:
        while monotonic() < deadline and not stop.is_set():
            try:
                current = life.acquire(owner, token, pool.binding, _TTL)
            except Busy:
                if epoch is not None:
                    raise
                stop.wait(0.25)
                continue
            if epoch is not None and current != epoch:
                raise RuntimeError("Lost pool lease")
            epoch = current
            wave = []
            for _ in hosts:
                if stop.is_set() or monotonic() >= deadline:
                    break
                try:
                    task = life.claim(owner, epoch)
                except Paused:
                    break
                if task is None:
                    break
                wave.append(task)
            # Reserve first. Never queue more dispatches than available threads.
            if wave:
                futures = [group.submit(dispatch, epoch, task) for task in wave]
                for future in futures:
                    future.result()
            else:
                stop.wait(0.25)
    return pool.stats()


def _token(path: Path, *, create: bool = False) -> str:
    _private(path.parent, directory=True)
    if create:
        value = secrets.token_hex(32)
        with os.fdopen(
            os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
        ) as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        return value
    _private(path)
    with path.open("rb") as stream:
        return stream.read(65).decode("ascii")


def _input() -> dict:
    raw = sys.stdin.buffer.read(_LIMIT + 1)
    if len(raw) > _LIMIT:
        raise ValueError("Oversize input")
    return decode_object(raw, max_depth=5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--workspace", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("install", "stage", "serve"):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument(
            "--credential",
            type=Path,
            required=True,
            help="Existing private file for serve, fresh destination otherwise",
        )
        if name != "stage":
            command.add_argument(
                "--workers", type=Path, help="Approved private SSH directory"
            )
        if name == "serve":
            command.add_argument(
                "--seconds", type=int, default=0, help="0 runs until SIGINT or SIGTERM"
            )
    commands.add_parser("submit").add_argument("--batch", required=True)
    commands.add_parser("status")
    args = parser.parse_args()
    try:
        life = Life(Database.from_env(), args.tenant, args.workspace)
        if args.action == "install":
            policy = _input()
            if not isinstance(policy.get("hosts"), dict):
                raise ValueError("Expected policy")
            binding = Residents(list(policy["hosts"]), args.workers).binding
            life.install(policy, binding, _token(args.credential, create=True))
        elif args.action == "submit":
            body = _input()
            if body.keys() != {"jobs"}:
                raise ValueError("Expected jobs")
            life.submit(args.batch, body["jobs"])
        elif args.action == "stage":
            life.stage(_token(args.credential, create=True))
        elif args.action == "serve":
            stop = Event()
            for sig in (signal.SIGINT, signal.SIGTERM):
                signal.signal(sig, lambda *_: stop.set())
            stats = serve(
                life, _token(args.credential), args.workers, stop, args.seconds
            )
            print(json.dumps(stats, sort_keys=True))
            return 0
        print(json.dumps(life.report(), sort_keys=True))
        return 0
    except (ValueError, RuntimeError, OSError, DurableError):
        print(
            "Pool operation stopped. Inspect status, private files and authority before retrying.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
