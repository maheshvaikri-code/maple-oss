"""Compare two signed Observe exports against independently supplied release policy."""

from __future__ import annotations

import argparse
import json
import os
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, NoReturn

from maple.observe import Ledger, ingest
from maple.observe.__main__ import _private_bytes
from maple.observe._quality import compare_runs
from maple.observe.contract import _identifier
from maple.observe.transport import _MAX_BATCH, _MAX_BYTES


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError("invalid arguments")


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = _Parser(description=__doc__, allow_abbrev=False)
    for name in ("tenant", "producer", "dataset", "baseline", "candidate"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument(
        "--case",
        action="append",
        required=True,
        help="Expected case ID. Repeat for every case.",
    )
    for name in ("key-file", "baseline-file", "candidate-file"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("minimum-bp", "maximum-drop-bp", "maximum-cost-nusd"):
        parser.add_argument("--" + name, type=int, required=True)
    return parser.parse_args(argv)


def _read(
    args: argparse.Namespace, release: str, path: Path, key: bytes
) -> dict[str, Any]:
    with TemporaryDirectory() as tmp:
        ledger = Ledger(Path(tmp) / "batch.db", args.tenant, capacity=_MAX_BATCH)
        count = ingest(
            ledger, _private_bytes(path, _MAX_BYTES), producer=args.producer, key=key
        )
        if count != 2 * len(args.case):
            raise ValueError("unexpected event count")
        events = {event.event_id: event for event in ledger.read()}

    def pair_id(case: str, kind: str) -> str:
        fields = [args.dataset, release, case, kind]
        return sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()

    samples = {}
    for case in args.case:
        samples[case] = (
            events.pop(pair_id(case, "model")),
            events.pop(pair_id(case, "eval")),
        )
    if events:
        raise ValueError("unexpected evidence")
    return dict(release=release, dataset=args.dataset, samples=samples)


def main(argv: list[str] | None = None) -> int:
    try:
        args = _arguments(argv)
        if os.name != "posix" or not 1 <= len(args.case) <= _MAX_BATCH // 2:
            raise ValueError("unsupported platform or case count")
        for name in (
            args.tenant,
            args.producer,
            args.dataset,
            args.baseline,
            args.candidate,
            *args.case,
        ):
            _identifier(name)
        key = _private_bytes(args.key_file, 32)
        report = compare_runs(
            _read(args, args.baseline, args.baseline_file, key),
            _read(args, args.candidate, args.candidate_file, key),
            tenant=args.tenant,
            dataset=args.dataset,
            cases=tuple(args.case),
            minimum_bp=args.minimum_bp,
            maximum_drop_bp=args.maximum_drop_bp,
            maximum_cost_nusd=args.maximum_cost_nusd,
        )
    except (OSError, ValueError, KeyError):
        print("Release evidence rejected.", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
