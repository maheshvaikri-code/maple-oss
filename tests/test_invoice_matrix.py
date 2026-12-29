# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Failure boundaries and deterministic invoice matrix summaries."""

import json
import subprocess
import sys
from unittest.mock import patch

import pytest

from tools import _enterprise_load as load
from tools import _invoice_matrix as matrix


def _sample(workers: int = 2, scale: int = 1) -> dict[str, object]:
    return dict(
        load._settings(1000, workers),
        warmup_runs=100,
        elapsed_ns=1000 * scale,
        workflows_per_second=1e9 / scale,
        p50_ns=scale,
        p95_ns=2 * scale,
        p99_ns=3 * scale,
        cpu_ns=10 * scale,
        peak_rss_bytes=1024 * scale,
    )


@pytest.mark.parametrize(
    "key,value",
    [
        ("warmup_runs", 100.0),
        ("warmup_runs", 99),
        ("workers", 4),
        ("runs", 999),
        ("python", "unknown"),
        ("platform", "unknown"),
        ("workload", "unknown"),
        ("elapsed_ns", 0),
        ("p50_ns", False),
        ("p99_ns", 1),
        ("workflows_per_second", float("nan")),
        ("workflows_per_second", float("inf")),
        ("workflows_per_second", 1e8),
        ("cpu_ns", True),
        ("cpu_ns", 0),
        ("peak_rss_bytes", 1.0),
        ("peak_rss_bytes", 2**63),
        ("extra", 1),
    ],
)
def test_reject_corrupt_sample(key: str, value: object) -> None:
    report = _sample()
    report[key] = value
    with pytest.raises(ValueError):
        matrix._parse(json.dumps(report).encode(), 2)


def test_invalid_json_shape_and_size() -> None:
    report = _sample()
    raw = json.dumps(report).encode()
    del report["cpu_ns"]
    for data in (
        b"private",
        b"[]",
        b'{"cpu_ns":10,' + raw[1:],
        raw + b" " * 4096,
        json.dumps(report).encode(),
    ):
        with pytest.raises(ValueError):
            matrix._parse(data, 2)


@pytest.mark.parametrize(
    "error",
    [
        subprocess.TimeoutExpired("private", 60),
        subprocess.CalledProcessError(1, "private"),
        OSError("private"),
    ],
)
def test_no_partial_output(
    error: Exception,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    first = subprocess.CompletedProcess([], 0, json.dumps(_sample()).encode())
    with patch.object(subprocess, "run", side_effect=[first, error]) as run:
        assert matrix.main([]) == 1
        assert run.call_count == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Invoice matrix failed.\n"


def test_fixed_arguments_and_platform(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    with patch.object(subprocess, "run") as run, patch.object(
        load, "exercise"
    ) as exercise:
        for args in (
            ["--workers", "2"],
            ["--sample", "3"],
            ["--sample", "02"],
            ["--sample", "8", "extra"],
        ):
            assert matrix.main(args) == 1
        monkeypatch.setattr(sys, "platform", "win32")
        assert matrix.main([]) == 1
        run.assert_not_called()
        exercise.assert_not_called()
    assert capsys.readouterr().out == ""


def test_balanced_rounds_and_summary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    order = [2, 4, 8, 4, 8, 2, 8, 2, 4] * 2
    results = [
        subprocess.CompletedProcess(
            [], 0, json.dumps(_sample(width, width * (i // 3 + 1))).encode()
        )
        for i, width in enumerate(order)
    ]
    with patch.object(subprocess, "run", side_effect=results) as run:
        assert matrix.main([]) == 0
        assert run.call_count == 18
        for call, width in zip(run.call_args_list, order):
            assert call.args[0] == [
                sys.executable,
                "-m",
                "tools._invoice_matrix",
                "--sample",
                str(width),
            ]
            assert call.kwargs == dict(timeout=60, capture_output=True, check=True)
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["release_ready"] is False
    assert report["rounds"] == 6
    assert report["warmup_runs"] == 100
    assert report["runs"] == 1000
    assert [row["workers"] for row in report["samples"]] == order
    assert len(report["summary"]) == 3
    for width, summary in zip((2, 4, 8), report["summary"]):
        assert summary == dict(
            workers=width,
            sample_count=6,
            measured_runs=6000,
            median_workflows_per_second=(1e9 / (3 * width) + 1e9 / (4 * width)) / 2,
            median_p50_ns=3.5 * width,
            median_p95_ns=7 * width,
            median_p99_ns=10.5 * width,
            median_cpu_ns=35 * width,
            max_peak_rss_bytes=6144 * width,
        )


@pytest.mark.parametrize("system,expected", [("linux", 7168), ("darwin", 7)])
def test_child_measurement_boundaries(
    system: str,
    expected: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from types import SimpleNamespace

    resource = SimpleNamespace(
        RUSAGE_SELF=0, getrusage=lambda who: SimpleNamespace(ru_maxrss=7)
    )
    monkeypatch.setitem(sys.modules, "resource", resource)
    monkeypatch.setattr(sys, "platform", system)
    events: list[object] = []

    def exercise(runs: int, workers: int) -> dict[str, object]:
        events.append((runs, workers))
        result = _sample(workers)
        for key in ("cpu_ns", "peak_rss_bytes", "warmup_runs"):
            del result[key]
        result.update(runs=runs, workflows_per_second=runs * 1e9 / 1000)
        return result

    def clock() -> int:
        events.append("clock")
        return len(events) * 10

    monkeypatch.setattr(load, "exercise", exercise)
    monkeypatch.setattr(matrix, "process_time_ns", clock)
    assert matrix.main(["--sample", "8"]) == 0
    assert events == [(100, 8), "clock", (1000, 8), "clock"]
    assert json.loads(capsys.readouterr().out) == dict(
        _sample(8), cpu_ns=20, peak_rss_bytes=expected
    )
