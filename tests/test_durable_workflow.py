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
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["postgres"][
        "steps"
    ]
    guard = steps[-1]
    assert guard["shell"] == "python"
    (tmp_path / "durable.xml").write_text(
        f"<testsuites><testsuite>{cases}</testsuite></testsuites>", encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, "-c", guard["run"]], cwd=tmp_path, timeout=10
    )
    assert result.returncode == expected
