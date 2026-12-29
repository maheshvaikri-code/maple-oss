"""The PostgreSQL gate must exercise the suite and reject partial runs."""

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/durable.yml"


def test_durable_requires_isolated_postgres() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["postgres"]
    assert not job.get("continue-on-error")
    assert job["timeout-minutes"] > 0
    assert all(not step.get("continue-on-error") for step in job["steps"])
    for scenario in ("replication", "commit_loss", "partition"):
        assert any(
            f"python -m tools.durable_{scenario}_drill" in step.get("run", "")
            for step in job["steps"]
        )
    script = next(
        step["run"]
        for step in job["steps"]
        if "pytest tests/durable" in step.get("run", "")
    )
    assert "mktemp -d" in script
    assert "--auth-host=reject" in script
    assert "listen_addresses=''" in script
    assert "MAPLE_TEST_POSTGRES=1" in script
    assert "MAPLE_PG_SOCKET=" in script
    assert "--junitxml=durable.xml" in script


@pytest.mark.parametrize(
    "cases,expected",
    [
        ("", 1),
        ("<testcase/><testcase><skipped/></testcase>", 1),
        ("<testcase/>", 0),
    ],
)
def test_durable_report_guard(tmp_path: Path, cases: str, expected: int) -> None:
    _check_report(tmp_path, cases, expected, -1)


@pytest.mark.parametrize(
    "cases,expected",
    [
        ("<testcase/>", 1),
        (
            "".join(
                f'<testcase classname="tests.{module}"/>'
                for module in (
                    "test_conditional",
                    "test_custody",
                    "test_failover",
                    "test_fleet_rotation",
                    "test_resume",
                    "test_rollback",
                )
            ),
            0,
        ),
    ],
)
def test_control_coverage(tmp_path: Path, cases: str, expected: int) -> None:
    _check_report(tmp_path, cases, expected, -2)


def _check_report(tmp_path: Path, cases: str, expected: int, index: int) -> None:
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["postgres"][
        "steps"
    ]
    guard = steps[index]
    assert guard["shell"] == "python"
    (tmp_path / "durable.xml").write_text(
        f"<testsuites><testsuite>{cases}</testsuite></testsuites>", encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, "-c", guard["run"]], cwd=tmp_path, timeout=10
    )
    assert result.returncode == expected


def test_qualification_exercises_enterprise_controls() -> None:
    config = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    # PyYAML's default loader treats the unquoted key "on" as True.
    triggers = config.get("on", config.get(True))
    assert "qualification/enterprise-*" in triggers["push"]["branches"]
    steps = config["jobs"]["postgres"]["steps"]
    run = "\n".join(step.get("run", "") for step in steps)
    assert "pip-audit" in run and "--strict --no-deps --disable-pip" in run
    assert "python -m pip freeze --all" in run
    for drill in ("durable_failover", "fleet_rotation"):
        assert f"python -m tools.{drill}_drill" in run
    for selection in (
        "tests/durable",
        "tests/monitoring",
        "tests/broker/test_fleet_rotation.py",
        "tests/broker/test_secure_agent_live.py",
        "tests/test_durable_workflow.py",
    ):
        assert selection in run


def test_invoice_matrix_is_required_after_load() -> None:
    job = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["postgres"]
    (step,) = [s for s in job["steps"] if "tools._invoice_matrix" in s.get("run", "")]
    assert "if" not in step and "continue-on-error" not in step
    assert step["shell"] == "bash"
    lines = step["run"].splitlines()
    assert lines[0] == "set -euo pipefail"
    assert lines[-2:] == [
        "python -m tools._enterprise_load",
        "python -m tools._invoice_matrix",
    ]
