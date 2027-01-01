"""Check that application and durable jobs still require test evidence."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _workflow(path: Path) -> dict:
    # Keep "on" and "false" as strings and never construct tagged objects.
    loader = yaml.BaseLoader(path.read_text(encoding="utf-8"))
    try:
        return dict(loader.get_single_data())
    finally:
        loader.dispose()


@pytest.mark.parametrize("profile", ["applications", "durable"])
def test_evidence_required_on_main(profile: str) -> None:
    path = ROOT / ".github/workflows" / f"{profile}.yml"
    config = _workflow(path)
    assert "main" in config["on"]["pull_request"]["branches"]
    assert {"main", "development"} <= set(config["on"]["push"]["branches"])
    assert config["permissions"] == {"contents": "read"}
    job = config["jobs"]["applications" if profile == "applications" else "postgres"]
    for item in [job, *job["steps"]]:
        assert item.get("continue-on-error", "false") == "false"
        assert "if" not in item
    steps = job["steps"]
    assert steps[0]["with"]["persist-credentials"] == "false"
    commands = "\n".join(step.get("run", "") for step in steps)
    if profile == "applications":
        assert "node apps/maple-web/tests/time-travel.mjs" in commands
        for module in (
            "time_travel",
            "travel_store",
            "travel_scenario",
            "timeline_engine",
            "timeline_history",
            "timeline_store",
            "timeline_network",
            "workflow_timeline",
        ):
            assert f"tests/test_{module}.py" in commands
        assert "node apps/maple-web/tests/studio-directory.mjs" in commands
        assert "node apps/maple-web/tests/studio-directory.mjs --native" in commands
        assert "python -m tools.studio_resilience_drill" in commands
        for module in ("native", "custody", "evidence", "resilience"):
            assert f"tests/test_studio_{module}.py" in commands
        assert "node apps/maple-web/tests/studio-identity.mjs" in commands
        assert "node apps/maple-web/tests/management-studio.mjs" in commands
        assert "bash tools/check_applications.sh" in commands
        commands = (ROOT / "tools/check_applications.sh").read_text(encoding="utf-8")
        for check in (
            "maple-bot --demo",
            "npm test",
            "node tests/browser.mjs",
            "node tests/design-core.mjs",
            "node tests/design-web.mjs",
            "node tests/designer/browser.mjs",
            "node --test tests/designer/canvas.test.mjs",
        ):
            assert check in commands
    else:
        assert steps[0]["with"]["fetch-depth"] == "0"
        assert "bash tests/durable/qualify_upgrade.sh" in commands
    assert commands.index("set -euo pipefail") < commands.index("python -m pytest")
    assert commands.index("--junitxml=") < commands.index(
        f"python tools/check_test_evidence.py {profile} "
    )


def test_matrix_provisions_private_reporting_database() -> None:
    path = ROOT / ".github/workflows/ci.yml"
    config = _workflow(path)
    steps = config["jobs"]["test"]["steps"]
    test = next(i for i, step in enumerate(steps) if step.get("name") == "Run tests")
    setup = next(step for step in steps[:test] if "initdb" in step.get("run", ""))
    assert setup["if"] == "runner.os != 'Windows' && matrix.python-version != '3.10'"
    for required in (
        "postgresql@17",
        "/usr/lib/postgresql/17/bin",
        "GITHUB_PATH",
        "pg8000",
    ):
        assert required in setup["run"]
    assert "continue-on-error" not in setup
