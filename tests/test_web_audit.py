"""Exercise the Web audit gate without contacting npm."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import BinaryIO
from unittest.mock import patch

import pytest

from tools import check_web_audit

CLEAN = b"""{
  "auditReportVersion": 2,
  "vulnerabilities": {},
  "metadata": {
    "vulnerabilities": {
      "info": 0, "low": 0, "moderate": 0, "high": 0, "critical": 0, "total": 0
    },
    "dependencies": {
      "prod": 1, "dev": 4, "optional": 1, "peer": 0, "peerOptional": 0, "total": 4
    }
  }
}"""


def _run(data: bytes, status: int = 0) -> int:
    def fake_npm(
        command: list[str], *, stdout: BinaryIO, **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        assert command[0] in {"npm", "npm.cmd"}
        assert command[1] == "audit"
        assert {"--json", "--include=dev", "--ignore-scripts"} <= set(command)
        assert kwargs["cwd"] == Path("apps/maple-web").resolve()
        assert kwargs["stderr"] == subprocess.DEVNULL
        stdout.write(data)
        return subprocess.CompletedProcess(command, status)

    with patch.object(subprocess, "run", side_effect=fake_npm):
        return check_web_audit.main()


def test_clean_report(capfd: pytest.CaptureFixture[str]) -> None:
    assert _run(CLEAN) == 0
    out, err = capfd.readouterr()
    assert "auditReportVersion" not in out + err


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"private",
        b"\xff",
        b"[]",
        b"{}",
        b"[" * 2000 + b"]" * 2000,
        CLEAN.replace(b'"auditReportVersion": 2', b'"auditReportVersion": 1'),
        CLEAN.replace(b"2,", b"2.0,"),
        CLEAN.replace(b"{", b'{"error":"private",', 1),
        CLEAN.replace(b"{}", b'{"private":{}}'),
        CLEAN.replace(b'"info": 0', b'"info": 1, "info": 0'),
        CLEAN.replace(b'"low": 0,', b""),
        CLEAN.replace(b'"low": 0', b'"low": false'),
        CLEAN.replace(b'"dev": 4', b'"dev": 0'),
        CLEAN.replace(b"4", b"3"),
        CLEAN.replace(b'"dev": 4', b'"dev": 5'),
        CLEAN.replace(b'"total": 4', b'"total": 0'),
        CLEAN.replace(b'"peer": 0', b'"peer": -1'),
        CLEAN.replace(b'"peer": 0', b'"peer": true'),
        CLEAN.replace(b'"total": 4', b'"total": 9'),
        CLEAN + b" " * check_web_audit.MAX_REPORT_BYTES,
    ],
    ids=lambda data: str(len(data)),
)
def test_invalid_evidence(data: bytes, capfd: pytest.CaptureFixture[str]) -> None:
    assert _run(data) != 0
    out, err = capfd.readouterr()
    assert "private" not in out + err
    assert "auditReportVersion" not in out + err


@pytest.mark.parametrize(
    "severity", ["info", "low", "moderate", "high", "critical", "total"]
)
def test_any_finding_fails_even_on_success_exit(severity: str) -> None:
    report = json.loads(CLEAN)
    report["metadata"]["vulnerabilities"][severity] = 1
    assert _run(json.dumps(report).encode()) != 0


def test_failed_scanner() -> None:
    assert _run(CLEAN, status=1) != 0


@pytest.mark.parametrize(
    "error", [FileNotFoundError("private"), subprocess.TimeoutExpired("private", 1)]
)
def test_unavailable_scanner(
    error: Exception, capsys: pytest.CaptureFixture[str]
) -> None:
    with patch.object(subprocess, "run", side_effect=error) as run:
        assert check_web_audit.main() != 0
        assert 0 < run.call_args.kwargs["timeout"] <= 120
    out, err = capsys.readouterr()
    assert "private" not in out + err


@pytest.mark.parametrize("directory", [".", "apps/maple-web"])
def test_project_config_rejected_before_launch(
    tmp_path: Path, directory: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    web = tmp_path / "apps" / "maple-web"
    web.mkdir(parents=True)
    (web / "package-lock.json").write_bytes(
        Path("apps/maple-web/package-lock.json").read_bytes()
    )
    (tmp_path / directory / ".npmrc").touch()
    monkeypatch.setattr(check_web_audit, "ROOT", tmp_path)
    with patch.object(subprocess, "run") as run:
        assert check_web_audit.main() != 0
        run.assert_not_called()
