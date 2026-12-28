# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Process and fault-injection checks for the private retrieval drill."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools import retrieval_lifecycle as trial

_RECEIPT = b'{"passed":true,"restored_documents":1,"scopes":3}\n'
_DENIED = b"Retrieval lifecycle failed\n"


@pytest.mark.parametrize("args", [(), ("sensitive",)])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_optimized_command(
    tmp_path: Path, args: tuple[str, ...], encoding: str
) -> None:
    result = subprocess.run(
        [sys.executable, "-O", "-m", "tools.retrieval_lifecycle", *args],
        cwd=Path(trial.__file__).resolve().parents[1],
        env={**os.environ, "TMPDIR": str(tmp_path), "PYTHONIOENCODING": encoding},
        capture_output=True,
        timeout=30,
    )
    if os.name == "posix" and not args:
        assert (result.returncode, result.stdout, result.stderr) == (0, _RECEIPT, b"")
    else:
        assert (result.returncode, result.stdout, result.stderr) == (1, b"", _DENIED)
    assert not list(tmp_path.iterdir())


def test_wrong_platform_refuses_before_storage(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["trial"])
    monkeypatch.setattr(trial, "TemporaryDirectory", lambda: pytest.fail("storage"))
    with monkeypatch.context() as patch:
        patch.setattr(os, "name", "other")
        assert trial.main() == 1
    assert capsys.readouterr() == ("", _DENIED.decode())


@pytest.mark.skipif(os.name != "posix", reason="POSIX storage")
@pytest.mark.parametrize("fault", ["denial", "storage", "search", "pin"])
def test_trial_fails_closed(
    fault: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["trial"])
    if fault == "denial":
        monkeypatch.setattr(trial.Corpus, "delete", lambda *args: None)
    elif fault == "storage":

        def unavailable(*args: object) -> None:
            raise OSError("sensitive")

        monkeypatch.setattr(trial.shutil, "copy", unavailable)
    elif fault == "search":
        monkeypatch.setattr(trial, "search", lambda *args: [])
    else:
        original = trial.Corpus

        def ignore_pin(
            path: Path,
            tenant: str,
            workspace: str,
            *,
            create: bool = False,
            expected: str | None = None,
        ) -> trial.Corpus:
            return original(path, tenant, workspace, create=create)

        monkeypatch.setattr(trial, "Corpus", ignore_pin)
    assert trial.main() == 1
    assert capsys.readouterr() == ("", _DENIED.decode())
