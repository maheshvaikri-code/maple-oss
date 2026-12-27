"""Operate synthetic Studio fleet channels. Only consume authenticated private pipes."""

from __future__ import annotations

import argparse
import os
import signal
import sys
import tempfile
from pathlib import Path
from threading import Event

from maple.durable import Database, DurableError
from maple.observe import Ledger
from tools._studio_control import _now, fleet
from tools._studio_control_metrics import project
from tools._studio_control_store import Store
from tools._studio_monitor import Monitor
from tools._studio_receiver import Receiver
from tools._studio_recovery import backup, restore
from tools._studio_reporting import readers
from tools._studio_stream import decode, encode, run
from tools._studio_telemetry import telemetry


def runtime_database() -> Database:
    return Database(
        os.environ["MAPLE_RUNTIME_USER"],
        os.environ["MAPLE_RUNTIME_DATABASE"],
        unix_sock=os.getenv("MAPLE_RUNTIME_SOCKET"),
        host=os.getenv("MAPLE_RUNTIME_HOST"),
        port=int(os.getenv("MAPLE_RUNTIME_PORT", "5432")),
        ca=os.getenv("MAPLE_RUNTIME_CA"),
        password=os.getenv("MAPLE_RUNTIME_PASSWORD"),
    )


def delivery_args(parser: argparse.ArgumentParser, *, required: bool) -> None:
    parser.add_argument("--delivery-queue", type=Path, required=required)
    parser.add_argument("--receiver-port", type=int, required=required)
    parser.add_argument("--receiver-ca", type=Path, required=required)
    parser.add_argument(
        "--receiver-format", choices=("webhook", "chat"), default="webhook"
    )


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("collect", "receive", "dispatch", "backup", "restore"):
        sub = actions.add_parser(name)
        sub.add_argument("--tenant", required=True)
        sub.add_argument("--workspace", required=True)
        if name in ("collect", "receive"):
            sub.add_argument("--cluster", required=True)
        if name in ("collect", "dispatch"):
            sub.add_argument(
                "--interval", type=float, default=30 if name == "collect" else 1
            )
            sub.add_argument(
                "--limit", type=int, help="Stop after this many iterations"
            )
        if name == "collect":
            sub.add_argument("--observe-ledger", type=Path)
            sub.add_argument("--observe-workspace")
            continue
        group = sub.add_mutually_exclusive_group(required=True)
        for prefix in ("", "shared-", "native-"):
            group.add_argument("--" + prefix + "directory", type=Path)
        sub.add_argument("--control-rules", required=True)
        if name != "restore":
            sub.add_argument("--control-journal", type=Path, required=True)
        if name == "dispatch":
            delivery_args(sub, required=True)
            sub.add_argument(
                "--drain",
                action="store_true",
                help="Send already queued records without importing more",
            )
        if name in ("backup", "restore"):
            sub.add_argument("--target", type=Path, required=True)
        if name == "restore":
            sub.add_argument("--backup", type=Path, required=True)
            sub.add_argument("--witness", required=True)
    args = parser.parse_args()
    if args.action in ("collect", "dispatch") and (
        not 1 <= args.interval <= 3600 or (args.limit is not None and args.limit < 1)
    ):
        parser.error("Use 1–3600 seconds and a positive limit")
    return args


def _collect(args: argparse.Namespace, stop: Event) -> None:
    path = args.observe_ledger
    if (path is None) != (args.observe_workspace is None) or (
        path and (not path.is_file() or args.observe_workspace != args.workspace)
    ):
        raise ValueError("Use a dedicated workspace ledger")
    ledger = Ledger(path, args.tenant) if path else None
    monitor = Monitor(
        *readers(runtime_database()),
        args.tenant,
        args.workspace,
        (lambda now: telemetry(ledger, args.tenant, now)) if ledger else None,
    )

    def emit(sample: dict) -> None:
        sys.stdout.buffer.write(
            encode(sample, args.tenant, args.workspace, args.cluster)
        )
        sys.stdout.buffer.flush()

    try:
        run(monitor.sample, emit, stop, args.interval, args.limit)
    finally:
        monitor.close()


def _receive(args: argparse.Namespace, store: Store, rules: dict) -> None:
    if args.cluster not in rules:
        raise ValueError("Unknown reporting cluster")
    for line in iter(lambda: sys.stdin.buffer.readline(4097), b""):
        now = _now()
        sample = decode(line, args.tenant, args.workspace, args.cluster, now)
        point, signals = project(sample, rules[args.cluster])
        store.record(args.cluster, point, signals, now, strict=True)


def _dispatch(args: argparse.Namespace, store: Store, stop: Event) -> None:
    receiver = Receiver(args.receiver_port, args.receiver_ca, args.receiver_format)
    queue = receiver.queue(args.delivery_queue, store)

    def send(item: dict) -> None:
        if item["cluster"] not in store._clusters:
            raise ValueError("Invalid delivery source")
        receiver(item)

    def tick() -> dict:
        if not args.drain:
            items = store.read(_now())["outbox"]
            queue.ingest(items, _now)
        return {"status": queue.deliver(send, _now)}

    run(
        tick,
        lambda row: print(row["status"], flush=True),
        stop,
        args.interval,
        args.limit,
    )


def _open(args: argparse.Namespace, path: Path) -> tuple[Store, dict]:
    profile = args.directory or args.native_directory or args.shared_directory
    kind = (
        "Directory"
        if args.directory
        else "Custody" if args.native_directory else "SharedDirectory"
    )
    return fleet(path, args.tenant, args.workspace, args.control_rules, kind, profile)


def main() -> None:
    args = _arguments()
    stop = Event()
    if args.action in ("collect", "dispatch"):
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        if args.action == "collect":
            return _collect(args, stop)
        if args.action == "restore":
            with tempfile.TemporaryDirectory() as tmp:
                reference, _ = _open(args, Path(tmp) / "scope")
                restore(reference, args.backup, args.target, args.witness, _now())
            return
        if args.action != "receive" and not args.control_journal.is_file():
            raise ValueError("Missing journal")
        store, rules = _open(args, args.control_journal)
        if args.action == "receive":
            _receive(args, store, rules)
        elif args.action == "backup":
            print(backup(store, args.target))
        else:
            _dispatch(args, store, stop)
    except (ValueError, KeyError, DurableError, OSError):
        raise SystemExit(
            "Fleet "
            + args.action
            + " stopped. Check scope, source, clock, storage and delivery continuity."
        ) from None


if __name__ == "__main__":
    main()
