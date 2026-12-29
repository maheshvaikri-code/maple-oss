"""Four alternating pairs of the optional local keyed ticket recovery lab."""

from __future__ import annotations

import asyncio
import io
import json
import math
import os
import sys
import tempfile
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from statistics import median
from typing import Iterator

_ENGINES = ("maple", "temporal")
_TIMINGS = ("setup_s", "recovery_s")
_EXPECTED = {"result": 1, "calls": 2, "updates": 1}


def _unique(fields: list[tuple[str, object]]) -> dict[str, object]:
    report = dict(fields)
    if len(report) != len(fields):
        raise ValueError("duplicate report field")
    return report


def _parse(raw: str, engine: str) -> dict[str, float]:
    report = json.loads(raw, object_pairs_hook=_unique)
    if (
        not isinstance(report, dict)
        or set(report) != {"engine", *_TIMINGS, *_EXPECTED}
        or report["engine"] != engine
    ):
        raise ValueError("unexpected recovery report")
    for key, expected in _EXPECTED.items():
        if type(report[key]) is not int or report[key] != expected:
            raise ValueError("incorrect ticket outcome")
    times = {}
    for key in _TIMINGS:
        value = report[key]
        if type(value) is not float or not math.isfinite(value) or value <= 0:
            raise ValueError("invalid duration")
        times[key] = value
    return times


@contextmanager
def _quiet_native_stdout() -> Iterator[None]:
    # The Temporal CLI inherits fd 1 and bypasses Python's redirect_stdout.
    sys.stdout.flush()
    inheritable = os.get_inheritable(1)
    with open(os.dup(1), "wb") as saved, open(os.devnull, "wb") as sink:
        os.dup2(sink.fileno(), 1)
        try:
            yield
        finally:
            os.dup2(saved.fileno(), 1, inheritable=inheritable)


def _sample(engine: str, root: Path) -> dict[str, float]:
    # Keep the SDK optional. The comparator audits each ledger before reporting.
    with _quiet_native_stdout(), redirect_stdout(io.StringIO()) as output:
        from benchmarks.durable_temporal import _maple, _temporal

        if engine == "maple":
            _maple(root)
        else:
            asyncio.run(asyncio.wait_for(_temporal(root), timeout=90))
    return _parse(output.getvalue(), engine)


def _run() -> dict[str, object]:
    trials = []
    for order in (_ENGINES, _ENGINES[::-1]) * 2:
        root = Path(tempfile.mkdtemp(prefix="maple-pair-", dir="/tmp"))
        print(
            f"Private synthetic ledgers retained at {root}", file=sys.stderr, flush=True
        )
        trials.append({engine: _sample(engine, root) for engine in order})
    medians = {
        engine: {
            key: median(trial[engine][key] for trial in trials) for key in _TIMINGS
        }
        for engine in _ENGINES
    }
    return {
        "trials": [{"order": list(trial), **trial} for trial in trials],
        "medians": medians,
        "release_ready": False,
    }


def main() -> int:
    """Print one complete JSON report, withholding partial results on failure."""
    if len(sys.argv) != 1:
        print("Usage: python -m benchmarks.paired_recovery", file=sys.stderr)
        return 2
    try:
        report = json.dumps(_run(), allow_nan=False)
    except Exception:
        print("Paired recovery failed. Check the local lab setup.", file=sys.stderr)
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
