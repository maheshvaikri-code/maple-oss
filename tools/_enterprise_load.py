# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Measure local in-memory workflow execution across two synthetic tenants."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import perf_counter_ns
from typing import NoReturn

from maple.autonomy.workflow import Workflow, WorkflowContext, WorkflowRun

_LIMIT = 4096
_WORKLOAD = "tenant-invoices-v1"
_PERCENTILES = ("p50_ns", "p95_ns", "p99_ns")


def _price(context: WorkflowContext) -> dict[str, int]:
    rate = {"north": 11, "south": 17}[context.state["tenant"]]
    return {"subtotal": context.state["units"] * rate}


def _bill(context: WorkflowContext) -> dict[str, int]:
    return {"total": context.state["subtotal"] + 25}


def _worker(indices: range, ready: Barrier) -> list[tuple[WorkflowRun, int]]:
    # A worker owns its checkpoint store. Synchronize after graph construction.
    workflow = Workflow(_WORKLOAD, max_steps=2, max_state_bytes=512)
    workflow.add_node("price", _price).unwrap()
    workflow.add_node("bill", _bill).unwrap()
    workflow.set_entry_point("price").unwrap()
    workflow.add_edge("price", "bill").unwrap()
    workflow.add_edge("bill").unwrap()
    samples = []
    ready.wait(timeout=10)
    for index in indices:
        state = dict(tenant=("north", "south")[index % 2], units=index // 2 + 1)
        start = perf_counter_ns()
        run = workflow.run(state, run_id=f"invoice-{index}").unwrap()
        samples.append((run, perf_counter_ns() - start))
    return samples


def _verify(samples: list[tuple[WorkflowRun, int]], indices: range) -> list[int]:
    times = []
    # Match each submission, including its identity, against an independent oracle.
    for (run, elapsed), index in zip(samples, indices, strict=True):
        units = index // 2 + 1
        tenant, subtotal = ("south", 17 * units) if index % 2 else ("north", 11 * units)
        expected = dict(
            tenant=tenant, units=units, subtotal=subtotal, total=subtotal + 25
        )
        if (
            run.run_id != f"invoice-{index}"
            or run.workflow_name != _WORKLOAD
            or run.status != "completed"
            or run.error is not None
            or run.completed_nodes != ["price", "bill"]
            or run.state != expected
            or any(type(run.state[k]) is not type(v) for k, v in expected.items())
            or elapsed <= 0
        ):
            raise ValueError("invalid workflow outcome")
        times.append(elapsed)
    return times


def _settings(runs: int, workers: int) -> dict[str, object]:
    if type(runs) is not int or not 100 <= runs <= 10000:
        raise ValueError("invalid run count")
    if type(workers) is not int or not 2 <= workers <= 16:
        raise ValueError("invalid worker count")
    return dict(
        workload=_WORKLOAD,
        runs=runs,
        workers=workers,
        platform=sys.platform,
        python=f"{sys.implementation.name}-{sys.version_info.major}.{sys.version_info.minor}",
    )


def exercise(runs: int = 400, workers: int = 4) -> dict[str, object]:
    """Measure closed-loop requests. Throughput excludes setup and verification."""
    settings = _settings(runs, workers)
    batches = [
        range(i * runs // workers, (i + 1) * runs // workers) for i in range(workers)
    ]
    starts: list[int] = []
    ready = Barrier(workers, action=lambda: starts.append(perf_counter_ns()))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(_worker, batch, ready) for batch in batches]
        samples = [job.result() for job in jobs]
        elapsed = perf_counter_ns() - starts[0]
    times = sorted(
        t
        for rows, batch in zip(samples, batches, strict=True)
        for t in _verify(rows, batch)
    )
    if elapsed < times[-1]:
        raise ValueError("invalid measurement")
    return dict(
        settings,
        elapsed_ns=elapsed,
        workflows_per_second=runs * 1e9 / elapsed,
        **{
            key: times[(p * runs - 1) // 100]
            for key, p in zip(_PERCENTILES, (50, 95, 99))
        },
    )


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def _baseline(raw: bytes, runs: int, workers: int) -> tuple[int, int, int]:
    if len(raw) > _LIMIT or raw.count(b"{") != 1 or b"[" in raw:
        raise ValueError("invalid baseline")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    return _metrics(obj, runs, workers)


def _metrics(obj: object, runs: int, workers: int) -> tuple[int, int, int]:
    settings = _settings(runs, workers)
    if (
        type(obj) is not dict
        or obj.keys()
        != settings.keys() | {*_PERCENTILES, "elapsed_ns", "workflows_per_second"}
        or any(
            type(obj[key]) is not type(val) or obj[key] != val
            for key, val in settings.items()
        )
        or any(type(obj[k]) is not int for k in (*_PERCENTILES, "elapsed_ns"))
        or not 0
        < obj["p50_ns"]
        <= obj["p95_ns"]
        <= obj["p99_ns"]
        <= obj["elapsed_ns"]
        <= 2**63 - 1
        or type(obj["workflows_per_second"]) is not float
        or obj["workflows_per_second"] != runs * 1e9 / obj["elapsed_ns"]
    ):
        raise ValueError("incompatible baseline")
    return obj["p95_ns"], obj["p99_ns"], obj["elapsed_ns"]


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError("invalid arguments")


def main(argv: list[str] | None = None) -> int:
    """Optionally compare against one bounded aggregate report from stdin."""
    parser = _Parser(
        prog="python -m tools._enterprise_load",
        description=__doc__,
        allow_abbrev=False,
        epilog="Example: python -m tools._enterprise_load --compare < baseline.json",
    )
    parser.add_argument("--runs", type=int, default=400, metavar="100..10000")
    parser.add_argument("--workers", type=int, default=4, metavar="2..16")
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Read baseline JSON from stdin and reject regressions over 20%%.",
    )
    try:
        args = parser.parse_args(argv)
        baseline = (
            _baseline(sys.stdin.buffer.read(_LIMIT + 1), args.runs, args.workers)
            if args.compare
            else None
        )
        report = exercise(args.runs, args.workers)
        if baseline:
            p95, p99, elapsed = baseline
            current95, current99, current_elapsed = _metrics(
                report, args.runs, args.workers
            )
            if (
                current95 * 5 > p95 * 6
                or current99 * 5 > p99 * 6
                # Equal counts: a 20% throughput drop means 25% longer elapsed.
                or current_elapsed * 4 > elapsed * 5
            ):
                print("Load regression detected.", file=sys.stderr)
                return 2
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        return 0
    except Exception:
        print("Load verification failed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
