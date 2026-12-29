# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Run six balanced rounds of isolated, correctness-checked invoice workloads."""

from __future__ import annotations

import json
import subprocess
import sys
from statistics import median
from time import process_time_ns

from tools import _enterprise_load as load

_WIDTHS = (2, 4, 8)
_ROUNDS = 6
_RUNS = 1000
_WARMUP = 100
_TIMEOUT_S = 60
_MEDIANS = ("workflows_per_second", *load._PERCENTILES, "cpu_ns")


def _measure(workers: int) -> dict[str, object]:
    import resource

    load._metrics(load.exercise(_WARMUP, workers), _WARMUP, workers)
    start = process_time_ns()
    report = load.exercise(_RUNS, workers)
    cpu_ns = process_time_ns() - start
    load._metrics(report, _RUNS, workers)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(
        report,
        warmup_runs=_WARMUP,
        cpu_ns=cpu_ns,
        peak_rss_bytes=rss * (1024 if sys.platform == "linux" else 1),
    )


def _parse(raw: bytes, workers: int) -> dict[str, float]:
    if len(raw) > load._LIMIT:
        raise ValueError("oversized sample")
    row = json.loads(raw.decode("utf-8"), object_pairs_hook=load._unique)
    if type(row) is not dict:
        raise ValueError("invalid sample")
    extra = ("cpu_ns", "peak_rss_bytes", "warmup_runs")
    for key in extra:
        if type(row.get(key)) is not int or not 0 < row[key] <= 2**63 - 1:
            raise ValueError("invalid sample field")
    if row["warmup_runs"] != _WARMUP:
        raise ValueError("invalid warmup")
    load._metrics({k: v for k, v in row.items() if k not in extra}, _RUNS, workers)
    return {k: v for k, v in row.items() if k not in ("workload", "platform", "python")}


def _sample(workers: int) -> dict[str, float]:
    child = subprocess.run(
        [sys.executable, "-m", "tools._invoice_matrix", "--sample", str(workers)],
        timeout=_TIMEOUT_S,
        capture_output=True,
        check=True,
    )
    return _parse(child.stdout, workers)


def _matrix() -> dict[str, object]:
    samples = []
    for index in range(_ROUNDS):
        offset = index % len(_WIDTHS)
        for width in _WIDTHS[offset:] + _WIDTHS[:offset]:
            samples.append(_sample(width))
    summary = []
    for width in _WIDTHS:
        rows = [row for row in samples if row["workers"] == width]
        summary.append(
            dict(
                workers=width,
                sample_count=len(rows),
                measured_runs=len(rows) * _RUNS,
                max_peak_rss_bytes=max(row["peak_rss_bytes"] for row in rows),
                **{
                    f"median_{key}": median(row[key] for row in rows)
                    for key in _MEDIANS
                },
            )
        )
    settings = load._settings(_RUNS, _WIDTHS[0])
    del settings["workers"]
    return dict(
        settings,
        rounds=_ROUNDS,
        warmup_runs=_WARMUP,
        samples=samples,
        summary=summary,
        release_ready=False,
    )


def main(argv: list[str] | None = None) -> int:
    """Emit one complete JSON report, withholding child diagnostics on failure."""
    args = sys.argv[1:] if argv is None else argv
    try:
        if sys.platform not in ("linux", "darwin"):
            raise ValueError("unsupported RSS units")
        if not args:
            report = _matrix()
        elif args in (["--sample", str(width)] for width in _WIDTHS):
            report = _measure(int(args[1]))
        else:
            raise ValueError("invalid arguments")
        print(json.dumps(report, allow_nan=False, sort_keys=True))
        return 0
    except Exception:
        print("Invoice matrix failed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
