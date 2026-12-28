"""Guard the installed Connect exercise without invoking a container engine."""

import os
import shlex
import subprocess
from pathlib import Path

import pytest

LAB = Path(__file__).parent / "installation"
SCRIPT = (LAB / "qualify.sh").read_text()
GATE = SCRIPT.split('test -s "$root/docker.json"', 1)[1].split("kind get clusters", 1)[
    0
]
RECEIPT = '{"checks":9,"connectors":3,"passed":true}\n'


def test_connect_image_uses_only_trial_scripts_and_installed_package() -> None:
    docker = (LAB / "Dockerfile").read_text()
    scripts = "connect_qualification.py _connect_probe.py _enterprise_delivery.py"
    assert f"COPY --chmod=0444 {scripts} /opt/tools/" in docker
    assert f'cp tools/{{{scripts.replace(" ", ",")}}} "$root/image/"' in SCRIPT
    assert (
        'USER 65532:65532\nENTRYPOINT ["python", "-I", "-B", "/opt/smoke.py"]' in docker
    )
    assert 'cmp "$root/docker.json" "$root/kind.json"' in SCRIPT


def test_installed_connect_limits() -> None:
    command = GATE.split("timeout ", 1)[1].split(">", 1)[0]
    assert shlex.split(command.replace("\\\n", " ")) == [
        "60",
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--read-only",
        "--cap-drop=ALL",
        "--network=none",
        "--security-opt=no-new-privileges",
        "--memory=256m",
        "--pids-limit=32",
        "--cpus=.5",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=8m,mode=0700,uid=65532,gid=65532",
        "--entrypoint=python",
        "maple-core:local-ci",
        "-I",
        "-B",
        "/opt/tools/connect_qualification.py",
    ]


@pytest.mark.skipif(os.name != "posix", reason="Hosted installation uses Bash")
@pytest.mark.parametrize(
    "stdout,stderr,code",
    [
        (RECEIPT, "", 0),
        (RECEIPT, "", 1),
        (RECEIPT, "unexpected diagnostic", 0),
        (RECEIPT + "unexpected data", "", 0),
        (RECEIPT.rstrip(), "", 0),
        ("", "", 0),
    ],
)
def test_restricted_run_requires_exact_receipt(
    tmp_path: Path, stdout: str, stderr: str, code: int
) -> None:
    # Run the actual shell comparison with only the outer command replaced.
    stub = """
set -euo pipefail
timeout() {
    printf '%s' "$output"
    printf '%s' "$diagnostic" >&2
    return "$status"
}
"""
    result = subprocess.run(
        ["bash", "-c", stub + GATE],
        env={
            "PATH": "/usr/bin:/bin",
            "root": str(tmp_path),
            "output": stdout,
            "diagnostic": stderr,
            "status": str(code),
        },
        capture_output=True,
        timeout=5,
    )
    if stdout == RECEIPT and not stderr and code == 0:
        assert result.returncode == 0
        assert result.stdout == RECEIPT.encode()
    else:
        assert result.returncode != 0
        assert not result.stdout
    assert not result.stderr
