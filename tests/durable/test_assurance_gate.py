"""Test recovery verdicts without requiring Git, PostgreSQL or user data."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from tools import recovery_assurance as gate

_LIMIT = 60_000_000_000
_GOOD = {
    "restore": dict(
        recovery_ns=_LIMIT, acknowledged=2, recovered=2, verified_files=1000
    ),
    "failover": dict(
        recovery_ns=1, acknowledged=2, recovered=2, replicas=1, refusals=2
    ),
    "partition": dict(
        recovery_ns=2, acknowledged=1, recovered=1, provider_calls=2, updates=1
    ),
    "wire": dict(precommit_rows=0, recovered=1, conflicts=1),
    "rolling": dict(probes=7, completed=7, overlaps=2, worst_probe_ns=30),
    "upgrade": dict(guarded_upgrade=1, prior_client=1, rollback_verified=1),
}


@pytest.fixture
def labs(monkeypatch: pytest.MonkeyPatch) -> dict[str, Mock]:
    scenarios = {name: Mock(return_value=row.copy()) for name, row in _GOOD.items()}
    monkeypatch.setattr(gate, "_scenarios", lambda: scenarios)
    return scenarios


def test_complete_lab_evidence(
    labs: dict[str, Mock], capsys: pytest.CaptureFixture[str]
) -> None:
    def restore() -> dict[str, int]:
        print("lab path is private")
        return _GOOD["restore"]

    labs["restore"].side_effect = restore
    assert gate.main() == 0
    output = capsys.readouterr()
    assert not output.err
    assert json.loads(output.out) == dict(
        profile="maple.recovery/1",
        status="passed",
        budget_ns=_LIMIT,
        acknowledged=5,
        lost=0,
        scenarios=_GOOD,
    )
    for lab in labs.values():
        lab.assert_called_once_with()


@pytest.mark.parametrize("name", _GOOD)
def test_every_counter_required_and_strict(name: str) -> None:
    row = _GOOD[name]
    for key, value in row.items():
        missing = row.copy()
        del missing[key]
        with pytest.raises(ValueError):
            gate._validate(name, missing)
        for bad in (True, False, float(value), str(value), -1, None):
            with pytest.raises(ValueError):
                gate._validate(name, {**row, key: bad})  # type: ignore[dict-item]
        if key.endswith("_ns"):
            with pytest.raises(TimeoutError):
                gate._validate(name, {**row, key: _LIMIT + 1})
        with pytest.raises(ValueError):
            gate._validate(name, {**row, key: int(value == 0)})
    with pytest.raises(ValueError):
        gate._validate(name, {**row, "other": 1})


@pytest.mark.parametrize("fault", ["missing", "failure", "budget", "loss"])
def test_no_partial_success_or_private_details(
    labs: dict[str, Mock], capsys: pytest.CaptureFixture[str], fault: str
) -> None:
    if fault == "missing":
        del labs["partition"]
    elif fault == "failure":
        labs["partition"].side_effect = RuntimeError("private details")
    elif fault == "budget":
        labs["partition"].return_value["recovery_ns"] = _LIMIT + 1
    else:
        labs["partition"].return_value["recovered"] = 0
    assert gate.main() == 1
    output = capsys.readouterr()
    assert not output.out and "private" not in output.err
    report = json.loads(output.err)
    assert report["status"] == "failed"
    assert report["stage"] == ("preflight" if fault == "missing" else "partition")
    labs["wire"].assert_not_called()


@pytest.mark.parametrize(
    "stages",
    [
        "",
        "seed upgrade rollback",
        "seed rollback upgrade inspect",
        "seed upgrade rollback inspect inspect",
        "seed upgrade rollback inspect",
    ],
)
def test_upgrade_requires_ordered_success(
    monkeypatch: pytest.MonkeyPatch, stages: str
) -> None:
    command = Mock()
    command.return_value.stdout = "".join(
        "maple.upgrade.v1 " + s + "\n" for s in stages.split()
    )
    monkeypatch.setattr(gate.subprocess, "run", command)
    if stages == "seed upgrade rollback inspect":
        assert gate._upgrade() == _GOOD["upgrade"]
    else:
        with pytest.raises(RuntimeError):
            gate._upgrade()
    assert command.call_args.kwargs["check"] is True
    assert set(command.call_args.kwargs["env"]) == {"LC_ALL", "PATH"}


def test_workflow_requires_live_assurance() -> None:
    path = Path(__file__).resolve().parents[2] / ".github/workflows/durable.yml"
    steps = yaml.safe_load(path.read_text())["jobs"]["postgres"]["steps"]
    assert any(
        s.get("run", "").strip().endswith("python -m tools.recovery_assurance")
        and not s.get("continue-on-error")
        for s in steps
    )


def test_durable_job_enables_graph_restore_before_pytest() -> None:
    path = Path(__file__).resolve().parents[2] / ".github/workflows/durable.yml"
    steps = yaml.safe_load(path.read_text())["jobs"]["postgres"]["steps"]
    job = next(s for s in steps if "python -m pytest tests/durable" in s.get("run", ""))
    setup, suite = job["run"].split("python -m pytest tests/durable", 1)
    assert "export MAPLE_GRAPH_RESTORE=1" in setup.splitlines()
    assert "python tools/check_test_evidence.py durable durable.xml" in suite
    assert not job.get("continue-on-error")
