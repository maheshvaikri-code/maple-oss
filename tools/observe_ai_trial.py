# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Run a disposable, provider-free trial with python -m tools.observe_ai_trial."""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.observe import Event, RateCard, usage
from maple.observe._quality import compare_runs
from maple.observe._spend import Budget

_TIMEOUT_SECONDS = 20
_TENANT = "trial"
_RATES = RateCard("fixture-v1", 5, 8, 1, 9)
_CASES = ("case1", "case2")
_LIMIT = 20
_ADMITTED, _DENIED = 10, 11


def _model(trace: str) -> Event:
    return Event(
        _TENANT,
        "fixture",
        "call." + trace,
        trace,
        0,
        "model",
        "ok",
        "agent",
        model="local-v1",
    )


def _priced(event: Event) -> Event:
    return usage(event, 3, 1, cached_tokens=1, rates=_RATES)


def _budget(path: Path) -> Budget:
    return Budget(path, _TENANT, period="p1", limit_nusd=_LIMIT)


def _worker() -> int:
    budget = _budget(Path(sys.argv[1]))
    event = _model(sys.argv[2])
    # All contenders open the same journal before the parent releases them.
    sys.stdout.buffer.write(b"R")
    sys.stdout.buffer.flush()
    if sys.stdin.buffer.read(1) != b"G":
        return 1
    try:
        admitted = budget.reserve(event, rates=_RATES, maximum_nusd=_LIMIT)
    except ValueError as exc:
        if exc.args == ("budget exhausted",):
            return _DENIED
        raise
    return _ADMITTED if admitted is True else 1


def _spawn(path: Path, trace: str) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [
            sys.executable,
            "-c",
            "from tools.observe_ai_trial import _worker; raise SystemExit(_worker())",
            str(path),
            trace,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )


def _race(path: Path) -> Event:
    deadline = time.monotonic() + _TIMEOUT_SECONDS

    def remaining() -> float:
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("worker deadline exceeded")
        return seconds

    traces = ("first", "second")
    with ExitStack() as stack:
        workers = []
        for trace in traces:
            process = stack.enter_context(_spawn(path, trace))
            stack.callback(process.kill)
            workers.append(process)
        for process in workers:
            if (
                process.stdout is None
                or not select.select([process.stdout], [], [], remaining())[0]
            ):
                raise TimeoutError("worker readiness timeout")
            if process.stdout.read(1) != b"R":
                raise RuntimeError("worker failed to start")
        for process in workers:
            if process.stdin is None:
                raise RuntimeError("missing worker input")
            process.stdin.write(b"G")
            process.stdin.flush()
        codes = [process.wait(timeout=remaining()) for process in workers]
    if sorted(codes) != [_ADMITTED, _DENIED]:
        raise RuntimeError("unexpected admission results")
    return _model(traces[codes.index(_ADMITTED)])


def _run(release: str, scores: tuple[int, int]) -> dict:
    samples = {}
    for case, score in zip(_CASES, scores):
        trace = release + "." + case
        call = _priced(_model(trace))
        evaluation = Event(
            _TENANT,
            "fixture",
            "score." + trace,
            trace,
            1,
            "eval",
            "ok",
            call.agent,
            model=call.model,
            score_bp=score,
        )
        samples[case] = (call, evaluation)
    return dict(dataset="offline-v1", release=release, samples=samples)


def _compare(candidate: dict) -> dict:
    return compare_runs(
        _run("v1", (9000, 8000)),
        candidate,
        tenant=_TENANT,
        dataset="offline-v1",
        cases=_CASES,
        minimum_bp=8000,
        maximum_drop_bp=100,
        maximum_cost_nusd=38,
    )


def exercise() -> dict:
    """Check admission, lost acknowledgements, recovery and paired regressions."""
    if os.name != "posix":
        raise RuntimeError("trial requires POSIX")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "budget.sqlite"
        event = _race(path)
        budget = _budget(path)
        reopened = budget.snapshot()
        if reopened["held_nusd"] != _LIMIT or reopened["pending"] != 1:
            raise RuntimeError("missing hold")
        if budget.reserve(event, rates=_RATES, maximum_nusd=_LIMIT) is not False:
            raise RuntimeError("duplicate dispatch")
        charge = _priced(event)
        if (
            budget.settle(charge) is not True
            or _budget(path).settle(charge) is not False
        ):
            raise RuntimeError("settlement replay failed")
        settled = budget.snapshot()
        if (
            settled["spent_nusd"] != 19
            or settled["available_nusd"] != 1
            or settled["pending"]
        ):
            raise RuntimeError("unexpected charge")

    candidate = _compare(_run("v2", (8950, 8100)))
    # A better mean masks a 900 bp drop on one case.
    regression = _compare(_run("v3", (8100, 9000)))
    if (
        candidate["passed"] is not True
        or regression["passed"] is not False
        or regression["worst_drop_bp"] != 900
    ):
        raise RuntimeError("unexpected comparison")
    return dict(
        workers=2,
        admitted=1,
        reopened=reopened,
        settled=settled,
        candidate=candidate,
        regression=regression,
    )


def main() -> int:
    """Print aggregate evidence only, returning nonzero on any trial failure."""
    try:
        print(json.dumps(exercise(), sort_keys=True))
    except Exception:
        print("Observe AI trial failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
