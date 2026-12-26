# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Run private reports, CI gates and signed batch exchange."""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Dict, Iterable, List, NoReturn, Optional, Tuple

from .analytics import alerts, prometheus, summarize
from .contract import _END_MS, _KINDS, Event, RateCard, _identifier, usage
from .dashboard import render
from .ledger import Ledger, _private_path
from .transport import _MAX_BYTES, ingest, sign

_LIMITS = (
    "min_quality_bp",
    "max_error_bp",
    "max_p95_ms",
    "max_cost_nusd",
    "max_quality_drop_bp",
)
_GROUPS = ("kind", "agent", "producer", "workflow", "model", "tool")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        super().error("Check arguments with --help.")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="maple-observe", description="Private MAPLE telemetry", allow_abbrev=False
    )
    parser.add_argument(
        "--db", type=Path, required=True, help="ledger in an owner-only directory"
    )
    parser.add_argument("--tenant", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in (
        "report",
        "check",
        "trace",
        "export",
        "ingest",
        "prune",
        "backup",
        "demo",
    ):
        sub = commands.add_parser(command, allow_abbrev=False)
        if command in ("report", "check", "export", "trace"):
            sub.add_argument("--start-ms", type=int)
            sub.add_argument("--end-ms", type=int, default=_END_MS)
        if command in ("report", "check"):
            sub.add_argument(
                "--baseline",
                action="store_true",
                help="compare preceding equal-length window",
            )
            for group in _GROUPS:
                sub.add_argument(
                    "--" + group, choices=_KINDS if group == "kind" else None
                )
            for name in _LIMITS:
                sub.add_argument("--" + name.replace("_", "-"), type=int)
            sub.add_argument("--min-count", type=int)
            sub.add_argument(
                "--format", choices=["json", "html", "prometheus"], default="json"
            )
        if command in ("export", "ingest", "backup"):
            sub.add_argument("path", type=Path)
        if command in ("export", "ingest"):
            sub.add_argument("--producer", required=True)
            sub.add_argument("--key-file", type=Path, required=True)
        if command == "trace":
            sub.add_argument("trace_id")
        if command == "prune":
            sub.add_argument("--before-ms", required=True, type=int)
            sub.add_argument(
                "--confirm",
                action="store_true",
                help="delete older events and advance replay floor",
            )
    return parser


def _demo() -> Iterable[Event]:
    """Two fixed windows with reproducible, deliberately different scores."""
    for i in range(1, 13):
        second = i > 6
        timestamp = (2000 if second else 1000) + i
        trace = f"demo-{i}"
        agent = ("support", "billing", "research")[i % 3]
        model = ("atlas", "cedar")[i % 2]
        for kind in ("model", "tool", "workflow", "eval"):
            event = Event(
                "demo",
                "example",
                f"{kind}-{i}",
                trace,
                timestamp,
                kind,
                "error" if i == 12 and kind == "tool" else "ok",
                agent,
                duration_ms=30 * i if kind == "model" else i * 3,
                workflow="triage",
                model=model if kind in ("model", "eval") else "",
                tool="lookup" if kind == "tool" else "",
                score_bp=(8500 if second else 9800) if kind == "eval" else None,
                parent_id="" if kind == "workflow" else f"workflow-{i}",
            )
            if kind == "model":
                card = RateCard("sample-v1", 1000, 3000, 100, 3000)
                event = usage(
                    event,
                    500 * i,
                    150 * i,
                    cached_tokens=50,
                    reasoning_tokens=20,
                    rates=card,
                )
            yield event


def _private_bytes(path: Path, limit: int) -> bytes:
    file = _private_path(path)
    info = file.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o600
    ):
        raise ValueError("expected private 0600 file")
    with file.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversized input")
    return data


def _export(path: Path, data: bytes) -> None:
    target = _private_path(path)
    with TemporaryDirectory(dir=target.parent) as folder:
        tmp = Path(folder) / "batch"
        tmp.touch(mode=0o600, exist_ok=False)
        tmp.write_bytes(data)
        os.link(tmp, target)


def _window(
    db: Ledger, args: argparse.Namespace
) -> Tuple[List[Event], Optional[List[Event]]]:
    start = db.floor_ms if args.start_ms is None else args.start_ms
    end = args.end_ms
    compare = getattr(args, "baseline", False)
    if start >= end or (compare and (args.start_ms is None or end == _END_MS)):
        raise ValueError("select a non-empty explicit comparison window")
    earliest = 2 * start - end if compare else start
    filters = {
        key: getattr(args, key)
        for key in _GROUPS
        if getattr(args, key, None) is not None
    }
    for value in filters.values():
        _identifier(value)
    rows = db.read(earliest, end)
    if earliest < db.floor_ms:
        raise ValueError("window crosses the retention floor")
    rows = [e for e in rows if all(getattr(e, k) == v for k, v in filters.items())]
    if compare:
        return [e for e in rows if e.timestamp_ms >= start], [
            e for e in rows if e.timestamp_ms < start
        ]
    return rows, None


def _summary(tenant: str, rows: List[Event]) -> Dict[str, Any]:
    result = summarize(rows)
    result["tenant"] = tenant
    return result


def _report(db: Ledger, args: argparse.Namespace) -> int:
    rows, prior = _window(db, args)
    current = _summary(db.tenant, rows)
    baseline = _summary(db.tenant, prior) if prior is not None else None
    limits = {name: getattr(args, name) for name in _LIMITS}
    if args.max_quality_drop_bp is not None and baseline is None:
        raise ValueError("quality drop needs a baseline")
    if (
        args.command == "check"
        and args.min_count is None
        and not any(x is not None for x in limits.values())
    ):
        raise ValueError("supply a gate")
    codes = alerts(current, baseline, **limits)
    if args.min_count is not None:
        if args.min_count < 1:
            raise ValueError("minimum count must be positive")
        if len(rows) < args.min_count:
            codes.append("sample_low")
        if prior is not None and len(prior) < args.min_count:
            codes.append("baseline_sample_low")
        if (
            args.min_quality_bp is not None or args.max_quality_drop_bp is not None
        ) and current["scored"] < args.min_count:
            codes.append("scored_sample_low")
        if args.max_p95_ms is not None and current["timed"] < args.min_count:
            codes.append("timed_sample_low")
        if args.max_cost_nusd is not None and current["model_calls"] < args.min_count:
            codes.append("model_sample_low")
        if (
            args.max_quality_drop_bp is not None
            and baseline is not None
            and baseline["scored"] < args.min_count
        ):
            codes.append("baseline_scored_sample_low")
    if args.format == "html":
        print(render(current, codes, baseline=baseline))
    elif args.format == "prometheus":
        print(prometheus(current), end="")
        print(f"maple_observe_alerts {len(codes)}")
    else:
        print(
            json.dumps(dict(current, alerts=codes, baseline=baseline), sort_keys=True)
        )
    return int(args.command == "check" and bool(codes))


def _run(args: argparse.Namespace) -> int:
    cmd = args.command
    if cmd == "demo" and args.tenant != "demo":
        raise ValueError("use demo tenant")
    if cmd not in ("demo", "ingest") and not args.db.exists():
        raise ValueError("missing database")
    db = Ledger(args.db, args.tenant)
    if cmd in ("report", "check"):
        return _report(db, args)
    if cmd == "demo":
        print(json.dumps({"added": db.append(_demo())}))
    elif cmd == "trace":
        _identifier(args.trace_id)
        rows, _ = _window(db, args)
        print(
            json.dumps([row.to_dict() for row in rows if row.trace_id == args.trace_id])
        )
    elif cmd == "prune":
        count = db.prune(args.before_ms, confirm=args.confirm)
        print(
            json.dumps(
                {"count": count, "confirmed": args.confirm, "floor_ms": db.floor_ms}
            )
        )
    elif cmd == "backup":
        db.backup(args.path)
    else:
        key = _private_bytes(args.key_file, 32)
        if cmd == "export":
            rows, _ = _window(db, args)
            _export(args.path, sign(rows, key))
            print(json.dumps({"exported": len(rows)}))
        else:
            added = ingest(
                db,
                _private_bytes(args.path, _MAX_BYTES),
                producer=args.producer,
                key=key,
            )
            print(json.dumps({"added": added}))
    return 0


def main() -> int:
    """Exit 0 on success, 1 on an alert in check, 2 on invalid input or storage."""
    args = _parser().parse_args()
    try:
        return _run(args)
    except (ValueError, OSError, OverflowError, RecursionError):
        print(
            f"maple-observe: {args.command} failed. "
            "Check input, tenant, window and private file permissions.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
