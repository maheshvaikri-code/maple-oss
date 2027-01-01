"""The Web gate must reject a green exit with missing qualification evidence."""

from __future__ import annotations

import os
import sys
from importlib import import_module
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from tests.test_gate_workflows import _workflow

ROOT = Path(__file__).resolve().parents[1]
gate = import_module("apps.maple-web.tests.web_qualification")


def test_application_job_requires_web_runtime() -> None:
    workflow = ROOT / ".github/workflows/applications.yml"
    steps = _workflow(workflow)["jobs"]["applications"]["steps"]
    commands = "\n".join(step.get("run", "") for step in steps)
    assert commands.index(
        "playwright install --with-deps chromium firefox webkit"
    ) < commands.index("bash tools/check_web_runtime.sh")
    script = (ROOT / "tools/check_web_runtime.sh").read_text()
    assert script.index("set -euo pipefail") < script.index(
        "python tests/web_qualification.py"
    )
    assert "node tests/engines.mjs" in script
    assert "python tests/fleet_trial.py" in script
    assert set(gate.BROWSERS) >= {
        "inference",
        "observe",
        "outbox",
        "networks",
        "connected",
        "enterprise",
        "live",
    }


def test_missing_disposable_case_or_skipped_module_fails(tmp_path: Path) -> None:
    report = tmp_path / "pytest.xml"
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", errors="0", failures="0", skipped="0")
    modules = {"test_platform_core.py", "test_delegation.py"}
    for file in modules:
        ET.SubElement(suite, "testcase", file=file, name="test_unrelated")
    for file, name in (
        ("test_platform_core.py", "test_isolation_restart_replay_and_both_workflows"),
        ("test_delegation.py", "test_durable_restart_replay_and_conflict"),
    ):
        ET.ElementTree(root).write(report)
        with pytest.raises(ValueError, match="Missing Web evidence"):
            gate.check_report(report, modules)
        ET.SubElement(suite, "testcase", file=file, name=name)
    ET.ElementTree(root).write(report)
    gate.check_report(report, modules)
    with pytest.raises(ValueError, match="test_new.py"):
        gate.check_report(report, modules | {"test_new.py"})
    suite.set("skipped", "1")
    ET.ElementTree(root).write(report)
    with pytest.raises(ValueError, match="skips"):
        gate.check_report(report, modules)


def test_browser_exit_zero_without_required_action_fails() -> None:
    with pytest.raises(RuntimeError, match="Chrome actions passed"):
        gate.trial(
            [sys.executable, "-c", "print('MV3 passed:')"],
            dict(os.environ),
            "MV3 passed:",
            "Chrome actions passed:",
        )


def test_report_refuses_declarations_and_multiple_suites(tmp_path: Path) -> None:
    report = tmp_path / "web.xml"
    for data in (
        "<!DOCTYPE testsuites><testsuites/>",
        "<testsuites><testsuite/><testsuite/></testsuites>",
    ):
        report.write_text(data)
        with pytest.raises(ValueError):
            gate.check_report(report, set())
