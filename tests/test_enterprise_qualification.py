"""Exercise the same entry point locally and in the required CI step."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from tools import enterprise_qualification as cli


def test_workflow_command() -> None:
    path = Path(__file__).resolve().parents[1] / ".github/workflows/durable.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["postgres"][
        "steps"
    ]
    command = "python -m tools.enterprise_qualification"
    (step,) = [item for item in steps if item.get("run") == command]
    assert "if" not in step and not step.get("continue-on-error")


def test_failure_exit_and_redaction(capsys: pytest.CaptureFixture[str]) -> None:
    error = subprocess.TimeoutExpired("private", 30, output=b"private")
    with patch.object(sys, "argv", ["qualification"]), patch(
        "subprocess.run", side_effect=error
    ) as launch:
        assert cli.main() == 1
    launch.assert_called_once()
    captured = capsys.readouterr()
    assert not captured.err and "private" not in captured.out
    report = json.loads(captured.out)
    assert report["completed_batches"] == 0 and report["batches"] == []
    assert report["passed"] is report["release_ready"] is False


def test_no_parameters(capsys: pytest.CaptureFixture[str]) -> None:
    with patch.object(sys, "argv", ["qualification", "private"]), patch.object(
        cli, "run"
    ) as run:
        assert cli.main() == 2
    run.assert_not_called()
    captured = capsys.readouterr()
    assert not captured.out and "private" not in captured.err
