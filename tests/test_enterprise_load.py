# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local workflow load, comparison and refusal boundaries."""

import io
import json
import sys
from threading import Barrier

import pytest

from maple.autonomy.workflow import WorkflowContext
from tools import _enterprise_load as load


def test_overlapping_workflows_and_uneven_batches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ready = Barrier(3, timeout=5)
    price = load._price

    def overlap(context: WorkflowContext) -> dict[str, int]:
        if context.run_id in {"invoice-0", "invoice-33", "invoice-67"}:
            ready.wait()
        return price(context)

    monkeypatch.setattr(load, "_price", overlap)
    report = load.exercise(101, 3)
    assert report["runs"] == 101
    assert report["workers"] == 3
    assert load._metrics(report, 101, 3)[2] > 0


@pytest.mark.parametrize(
    "runs,workers", [(99, 2), (10001, 2), (100, 1), (100, 17), (True, 4), (100, False)]
)
def test_bounds(runs: int, workers: int) -> None:
    with pytest.raises(ValueError):
        load.exercise(runs, workers)


def test_missing_duplicate_wrong_tenant_and_incorrect_amount() -> None:
    indices = range(2)
    rows = load._worker(indices, Barrier(1))
    assert rows[0][0].state["total"] == 36
    assert rows[1][0].state["total"] == 42
    for invalid in (rows[:-1], rows + rows, rows[:1] * 2, rows[::-1]):
        with pytest.raises(ValueError):
            load._verify(invalid, indices)
    state = rows[0][0].state
    for key, value in (("tenant", "south"), ("total", 42), ("units", True)):
        original = state[key]
        state[key] = value
        with pytest.raises(ValueError):
            load._verify(rows, indices)
        state[key] = original


def _report(
    elapsed: int = 1000000, p95: int = 10000, p99: int = 15000
) -> dict[str, object]:
    return dict(
        load._settings(100, 2),
        p50_ns=5000,
        p95_ns=p95,
        p99_ns=p99,
        elapsed_ns=elapsed,
        workflows_per_second=100 * 1e9 / elapsed,
    )


@pytest.mark.parametrize(
    "key,value",
    [
        ("platform", "unknown"),
        ("python", "other"),
        ("runs", 100.0),
        ("workers", 3),
        ("workload", "different"),
        ("p50_ns", True),
        ("p95_ns", 0),
        ("p99_ns", 9000),
        ("elapsed_ns", 100),
        ("workflows_per_second", 1.0),
        ("workflows_per_second", float("nan")),
        ("extra", 1),
    ],
)
def test_incompatible_baselines(key: str, value: object) -> None:
    report = _report()
    report[key] = value
    with pytest.raises(ValueError):
        load._baseline(json.dumps(report).encode(), 100, 2)


@pytest.mark.parametrize(
    "candidate,code",
    [
        (_report(), 0),
        (_report(1250020, 12000, 18000), 0),
        (_report(1250021), 2),
        (_report(p95=12001), 2),
        (_report(p99=18001), 2),
    ],
)
def test_comparison_thresholds(
    candidate: dict[str, object],
    code: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Float division rounds a 20% throughput drop past the limit for this pair.
    baseline = json.dumps(_report(1000016)).encode()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(baseline)))
    monkeypatch.setattr(load, "exercise", lambda runs, workers: candidate)
    assert load.main(["--compare", "--runs", "100", "--workers", "2"]) == code
    output = capsys.readouterr()
    if code:
        assert output.out == ""
        assert "regression" in output.err
    else:
        assert json.loads(output.out) == candidate
        assert output.err == ""


def test_bad_input_and_runtime_failure_redacted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = json.dumps(_report()).encode()
    for invalid in (b"private", b"[]", b'{"runs":100,' + raw[1:], raw + b" " * 4096):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(invalid)))
        assert load.main(["--compare", "--runs", "100", "--workers", "2"]) == 1
    assert load.main(["--private"]) == 1

    def broken(context: WorkflowContext) -> dict[str, int]:
        raise ValueError("private")

    monkeypatch.setattr(load, "_bill", broken)
    assert load.main([]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Load verification failed.\n" * 6


def test_cli_aggregate_only(capsys: pytest.CaptureFixture[str]) -> None:
    assert load.main([]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert load._baseline(output.out.encode(), 400, 4)[0] > 0
