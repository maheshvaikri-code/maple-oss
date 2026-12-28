"""Guard the isolated installation exercise even when Docker is unavailable."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from maple.cli import doctor_report
from tests.installation.smoke import verify

LAB = Path(__file__).parent / "installation"


def test_restricted_job() -> None:
    job = json.loads((LAB / "job.json").read_bytes())
    assert job["kind"] == "Job" and job["metadata"]["namespace"] == "maple-test"
    spec = job["spec"]
    assert spec["backoffLimit"] == 0 and spec["activeDeadlineSeconds"] <= 90
    pod = spec["template"]["spec"]
    assert not set(pod).intersection(
        {"hostNetwork", "hostPID", "hostIPC", "volumes", "initContainers"}
    )
    assert pod["restartPolicy"] == "Never"
    assert pod["automountServiceAccountToken"] is False
    assert pod["enableServiceLinks"] is False
    assert pod["securityContext"] == dict(
        runAsNonRoot=True,
        runAsUser=65532,
        runAsGroup=65532,
        seccompProfile=dict(type="RuntimeDefault"),
    )
    (container,) = pod["containers"]
    assert container["imagePullPolicy"] == "Never"
    assert container["image"] == "maple-core:local-ci"
    assert container["securityContext"] == dict(
        allowPrivilegeEscalation=False,
        readOnlyRootFilesystem=True,
        capabilities=dict(drop=["ALL"]),
    )
    assert set(container["resources"]["limits"]) == {
        "cpu",
        "memory",
        "ephemeral-storage",
    }


def test_only_prepared_wheels_and_pinned_images() -> None:
    docker = (LAB / "Dockerfile").read_text()
    assert re.search(r"^FROM python:[^@\s]+@sha256:[a-f0-9]{64}$", docker, re.M)
    assert "--no-index --find-links=/wheels" in docker
    assert "USER 65532:65532" in docker
    script = (LAB / "qualify.sh").read_text()
    assert re.search(r"^node=kindest/node:[^@\s]+@sha256:[a-f0-9]{64}$", script, re.M)


def test_no_local_cluster_selection() -> None:
    if os.name == "posix":
        result = subprocess.run(
            ["bash", str(LAB / "qualify.sh")],
            env={"PATH": "/usr/bin:/bin"},
            timeout=5,
            capture_output=True,
        )
        assert result.returncode == 1
        assert not result.stdout and not result.stderr


def test_installed_report_contract() -> None:
    report = doctor_report()
    expected = report["version"]
    verify(report, expected)
    checks = report["checks"].copy()
    del checks["execution"]
    for invalid in [
        dict(report, status="ERROR"),
        dict(report, checks=dict(checks, unrelated=True)),
        dict(report, checks=dict(checks, execution=1)),
        dict(report, checks=None),
        dict(report, ready=False),
        dict(report, network=True),
        dict(report, version="wrong"),
        dict(report, unexpected="internal"),
    ]:
        with pytest.raises(RuntimeError, match="installed runtime check failed"):
            verify(invalid, expected)
