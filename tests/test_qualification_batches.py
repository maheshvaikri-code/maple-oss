"""Checks for bounded qualification across fresh interpreters."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from tools import _qualification_batches as batches

_NAMES = {"delivery", "review", "lifecycle", "quality"}


def _payload() -> dict[str, Any]:
    return dict(
        fingerprint="a" * 64,
        checks={name: dict(completed=20, median_ns=10.5, p95_ns=12) for name in _NAMES},
    )


def _worker(payload: dict[str, Any]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess([], 0, json.dumps(payload).encode())


@pytest.mark.parametrize(
    "failure",
    [
        OSError("private"),
        subprocess.TimeoutExpired("private", 30),
        subprocess.CompletedProcess([], 1, json.dumps(_payload()).encode()),
        subprocess.CompletedProcess([], 0, b"private"),
        subprocess.CompletedProcess([], 0, b"\xff"),
        subprocess.CompletedProcess([], 0, b'{"checks": {}, "checks": {}}'),
        subprocess.CompletedProcess([], 0, b"[" * 5000),
        _worker(dict(_payload(), fingerprint="b" * 64)),
    ],
)
def test_partial_batches_stop_without_leaking(
    failure: object, capsys: pytest.CaptureFixture[str]
) -> None:
    good = _payload()
    with patch.object(
        subprocess, "run", side_effect=[_worker(good), failure]
    ) as launch:
        result = batches.run()
    assert launch.call_count == 2
    assert result["passed"] is result["release_ready"] is False
    assert result["completed_batches"] == 1
    assert result["batches"] == [good["checks"]]
    assert "private" not in json.dumps(result)
    assert "a" * 64 not in json.dumps(result)
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    "invalid",
    [
        dict(completed=19),
        dict(completed=20.0),
        dict(completed=True),
        dict(median_ns=True),
        dict(median_ns=0.0),
        dict(median_ns=float("nan")),
        dict(median_ns=12.5),
        dict(median_ns=1.25),
        dict(p95_ns=float("inf")),
        dict(p95_ns=12.0),
        dict(p95_ns=30_000_000_000),
        dict(evidence="private"),
    ],
)
def test_invalid_measurement_rejected(invalid: dict[str, object]) -> None:
    payload = _payload()
    payload["checks"]["review"].update(invalid)
    with patch.object(subprocess, "run", return_value=_worker(payload)):
        result = batches.run()
    assert result["passed"] is False
    assert result["batches"] == []


@pytest.mark.parametrize(
    "invalid",
    [dict(fingerprint="A" * 64), dict(fingerprint=1), dict(checks={}), dict(extra=1)],
)
def test_invalid_projection_rejected(invalid: dict[str, object]) -> None:
    with patch.object(
        subprocess, "run", return_value=_worker(dict(_payload(), **invalid))
    ):
        assert batches.run()["completed_batches"] == 0


def test_real_qualification_in_three_interpreters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    with patch.object(subprocess, "run", wraps=subprocess.run) as launch:
        result = batches.run()
    assert launch.call_count == 3
    for call in launch.call_args_list:
        assert call.args == (
            [sys.executable, "-E", "-m", "tools._qualification_batches"],
        )
        assert call.kwargs["timeout"] == 30
        assert call.kwargs["cwd"] == Path(__file__).resolve().parents[1]
    assert result.keys() == {
        "passed",
        "release_ready",
        "blockers",
        "completed_batches",
        "batches",
    }
    assert result["passed"] is True
    assert result["release_ready"] is False
    assert result["blockers"] == [
        "deployment",
        "cross-host recovery",
        "independent assessment",
        "representative benchmarks",
        "24-hour soak",
        "release approval",
        "operational sign-off",
    ]
    assert result["completed_batches"] == len(result["batches"]) == 3
    for batch in result["batches"]:
        assert batch.keys() == _NAMES
        for check in batch.values():
            assert check.keys() == {"completed", "median_ns", "p95_ns"}
            assert check["completed"] == 20
            assert 0 < check["median_ns"] <= check["p95_ns"]


def _report() -> dict[str, Any]:
    checks = _payload()["checks"]
    for check in checks.values():
        check.update(status="passed", evidence=dict(completed=1, archive="verified"))
    return dict(
        schema="maple.local.qualification/1",
        passed=True,
        release_ready=False,
        blockers=list(batches._BLOCKERS),
        iterations=20,
        checks=checks,
    )


@pytest.mark.parametrize(
    "changes",
    [
        dict(schema="wrong"),
        dict(passed=1),
        dict(release_ready=0),
        dict(iterations=20.0),
        dict(blockers=[]),
        dict(checks={}),
    ],
)
def test_worker_requires_v1_success(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        batches._project(dict(_report(), **changes))


@pytest.mark.parametrize(
    "changes", [dict(completed=19), dict(status="failed"), dict(evidence={})]
)
def test_worker_requires_full_check_coverage(changes: dict[str, Any]) -> None:
    report = _report()
    report["checks"]["delivery"].update(changes)
    with pytest.raises(ValueError):
        batches._project(report)


def test_fingerprint_tracks_only_canonical_evidence() -> None:
    report = _report()
    check = report["checks"]["review"]
    first = batches._project(report)
    assert "archive" not in json.dumps(first)
    check.update(median_ns=11.0, evidence=dict(archive="verified", completed=1))
    assert batches._project(report)["fingerprint"] == first["fingerprint"]
    check["evidence"]["archive"] = "unavailable"
    assert batches._project(report)["fingerprint"] != first["fingerprint"]


def test_combined_minimum_exceeds_process_deadline() -> None:
    payload = _payload()
    for check in payload["checks"].values():
        check.update(median_ns=700_000_000.0, p95_ns=700_000_000)
    with patch.object(subprocess, "run", return_value=_worker(payload)):
        result = batches.run()
    assert result["passed"] is False
    assert result["batches"] == []
