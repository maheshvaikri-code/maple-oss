# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""End-to-end checks for the offline AI controls trial."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools import observe_ai_trial as trial


def test_missing_evidence_is_rejected() -> None:
    incomplete = trial._run("v2", (8950, 8100))
    incomplete["samples"].popitem()
    with pytest.raises(ValueError, match="coverage"):
        trial._compare(incomplete)


@pytest.mark.skipif(os.name != "posix", reason="POSIX storage")
def test_worker_storage_failure_is_not_counted_as_denial(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="worker failed"):
        trial._race(tmp_path / "missing" / "budget.sqlite")
    assert not list(tmp_path.iterdir())


def test_failure_redacts_details(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken() -> dict:
        raise RuntimeError("sensitive-location")

    monkeypatch.setattr(trial, "exercise", broken)
    assert trial.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Observe AI trial failed\n"


def test_unsupported_platform_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(os, "name", "unsupported")
        with pytest.raises(RuntimeError, match="POSIX"):
            trial.exercise()


@pytest.mark.skipif(os.name != "posix", reason="POSIX storage")
def test_timeout_reaps_workers(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    workers: list[subprocess.Popen[bytes]] = []
    spawn = trial._spawn

    def capture(path: Path, trace: str) -> subprocess.Popen[bytes]:
        worker = spawn(path, trace)
        workers.append(worker)
        return worker

    monkeypatch.setattr(trial, "_spawn", capture)
    monkeypatch.setattr(trial, "_TIMEOUT_SECONDS", 0)
    with pytest.raises(TimeoutError):
        trial._race(tmp_path / "budget.sqlite")
    assert workers and all(worker.returncode is not None for worker in workers)


@pytest.mark.skipif(os.name != "posix", reason="POSIX storage")
def test_module_runs_offline_and_reports_only_aggregates() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tools.observe_ai_trial"],
        capture_output=True,
        text=True,
        check=True,
        timeout=45,
    )
    assert result.stderr == ""
    snapshot = dict(
        limit_nusd=20,
        held_nusd=20,
        spent_nusd=0,
        available_nusd=0,
        pending=1,
        settled=0,
        overages=0,
    )
    comparison = dict(
        passed=True,
        cases=2,
        failed_cases=0,
        baseline_cost_nusd=38,
        candidate_cost_nusd=38,
        minimum_candidate_bp=8100,
        worst_drop_bp=50,
        over_budget=False,
    )
    assert json.loads(result.stdout) == {
        "workers": 2,
        "admitted": 1,
        "reopened": snapshot,
        "settled": dict(
            snapshot, held_nusd=0, spent_nusd=19, available_nusd=1, pending=0, settled=1
        ),
        "candidate": comparison,
        "regression": dict(comparison, passed=False, failed_cases=1, worst_drop_bp=900),
    }
