"""Checks for the disposable Studio access drill."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import _enterprise_access as access
from tools._studio_directory import Directory

posix = pytest.mark.skipif(os.name != "posix", reason="Private POSIX storage")
EXPECTED = {
    "audit_events": 15,
    "live_sessions": 1,
    "logins": 4,
    "refusals": 6,
    "stale_conflicts": 1,
}


def test_unsupported_host_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(access, "os", SimpleNamespace(name="nt"))
    with pytest.raises(RuntimeError, match="POSIX"):
        access.exercise()


@posix
def test_independent_concurrent_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    roots: list[Path] = []
    verify = access._verify

    def observe(path: Path) -> dict[str, object]:
        assert path.parent.is_dir()
        roots.append(path.parent)
        return verify(path)

    monkeypatch.setattr(access, "_verify", observe)
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(access.exercise) for _ in range(2)]
        assert [job.result(timeout=30) for job in jobs] == [EXPECTED, EXPECTED]
    assert len(roots) == len(set(roots)) == 2
    assert all(not root.exists() for root in roots)


@posix
def test_cli_only_counts(capsys: pytest.CaptureFixture[str]) -> None:
    assert access.main() == 0
    output = capsys.readouterr()
    assert json.loads(output.out) == EXPECTED
    assert not output.err


@posix
@pytest.mark.parametrize("fault", ["permit", "storage"])
def test_invalid_denial_fails_closed(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    check = Directory.check

    def faulty(self: Directory, session: str, *, touch: bool = False) -> str:
        try:
            return check(self, session, touch=touch)
        except ValueError:
            if fault == "storage":
                raise ValueError("storage unavailable")
            return "author"

    monkeypatch.setattr(Directory, "check", faulty)
    with pytest.raises(RuntimeError):
        access.exercise()


@posix
def test_missing_audit_evidence_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = Directory.snapshot

    def incomplete(self: Directory) -> dict:
        state = snapshot(self)
        state["audit"] = [
            event for event in state["audit"] if event["action"] != "revoke"
        ]
        return state

    monkeypatch.setattr(Directory, "snapshot", incomplete)
    with pytest.raises(RuntimeError):
        access.exercise()


@posix
def test_failure_redacted_and_cleaned(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    paths: list[Path] = []

    def fail(self: Directory, session: str, *, touch: bool = False) -> str:
        paths.append(self.path)
        raise RuntimeError(f"{self.path} {session}")

    monkeypatch.setattr(Directory, "check", fail)
    assert access.main() == 1
    assert len(paths) == 1 and not paths[0].parent.exists()
    output = capsys.readouterr()
    assert not output.out and output.err == "Access verification failed\n"
