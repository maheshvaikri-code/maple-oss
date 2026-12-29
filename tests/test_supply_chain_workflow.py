"""Guard the ordering, privileges and failures of supply-chain checks."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"


def job(name: str, key: str) -> dict:
    config = yaml.load((WORKFLOWS / f"{name}.yml").read_text(), Loader=yaml.BaseLoader)
    result = config["jobs"][key]
    assert isinstance(result, dict)
    return result


def test_security_checks_are_required_before_install() -> None:
    security = job("security", "security")
    assert security["permissions"] == {"contents": "read"}
    steps = security["steps"]
    assert steps[0]["with"] == {"persist-credentials": "false", "fetch-depth": "0"}
    commands = "\n".join(s.get("run", "") for s in steps)
    gates = [
        "tools/check_secrets.py",
        "tools/lock_inventory.py",
        "tools/check_web_audit.py",
        "pip install",
        "tests/connect/test_credentials.py",
        "tests/connect/test_vault.py",
        "pip-audit --format=json",
        "bandit -r maple/",
    ]
    positions = [commands.index(g) for g in gates]
    assert positions == sorted(positions)
    for step in steps[:-1]:
        assert "continue-on-error" not in step and "if" not in step
    assert "|| true" not in commands
    upload = next(s for s in steps if "upload-artifact@" in s.get("uses", ""))
    assert upload["with"]["if-no-files-found"] == "error"
    assert upload["with"]["path"] == "inventory.json"


@pytest.mark.parametrize("event", ["pull_request", "push", "schedule"])
def test_range_selection(event: str, tmp_path: Path) -> None:
    steps = job("security", "security")["steps"]
    gate = next(s for s in steps if "tools/check_secrets.py" in s.get("run", ""))
    assert "github.event.pull_request.base.sha" in gate["env"]["PR_BASE"]
    assert "github.event.before" in gate["env"]["BEFORE"]
    # Only exercise the bash invocation on the security job's host family.
    if os.name == "nt":
        assert "--base" in gate["run"]
        return
    env = dict(os.environ, GITHUB_EVENT_NAME=event, PR_BASE="p", BEFORE="b")
    script = 'python() { printf "%s\\n" "$*"; return 2; }\n' + gate["run"]
    result = subprocess.run(
        ["bash", "-e", "-c", script],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    args = result.stdout.split()
    assert args[0] == "tools/check_secrets.py"
    assert (
        args[1:]
        == {
            "pull_request": ["--base", "p"],
            "push": ["--base", "b"],
            "schedule": [],
        }[event]
    )


@pytest.mark.parametrize(
    "name,key", [("ci", "build"), ("release", "release-from-tag"), ("publish", "build")]
)
def test_distributions_checked_after_build(name: str, key: str) -> None:
    steps = job(name, key)["steps"]
    commands = "\n".join(s.get("run", "") for s in steps)
    assert (
        commands.index("python -m build")
        < commands.index("python -m tools.check_distributions")
        < commands.index("twine check")
    )


def test_build_rehearses_signed_evidence_before_install_and_upload() -> None:
    build = job("ci", "build")
    steps = build["steps"]
    commands = [step.get("run", "") for step in steps]
    (trial,) = [i for i, cmd in enumerate(commands) if "tools.evidence_trial" in cmd]
    assert "continue-on-error" not in build
    assert set(steps[trial]) == {"name", "run"}
    assert commands[trial].splitlines() == [
        "set -euo pipefail",
        'python -m venv "$RUNNER_TEMP/evidence"',
        'source "$RUNNER_TEMP/evidence/bin/activate"',
        "python -m pip install --only-binary=:all: "
        "-c tools/durable-ci.lock cryptography",
        'python -m tools.evidence_trial "$GITHUB_SHA" '
        '"$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"',
    ]
    assert commands.index("twine check dist/*") < trial
    assert trial < next(
        i for i, cmd in enumerate(commands) if "pip install dist/" in cmd
    )
    assert trial < next(
        i for i, s in enumerate(steps) if "upload-artifact@" in s.get("uses", "")
    )
