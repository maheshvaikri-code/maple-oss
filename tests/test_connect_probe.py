"""Worker process receipts and negative controls for the local lookup trial."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from maple.connect import local
from maple.connect.contract import ConnectError
from tools import _connect_probe

_SCRIPT = Path(_connect_probe.__file__).resolve()


def _invoke(directory: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(_SCRIPT), *args],
        cwd=directory,
        env={} if os.name == "posix" else {"SystemRoot": os.environ["SystemRoot"]},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=15,
    )


@pytest.mark.parametrize(
    "name,fixture",
    [
        ("catalog.lookup", "catalog.csv"),
        ("records.lookup", "records.json"),
        ("inventory.lookup", "inventory.sqlite"),
    ],
)
def test_real_handler_receipt(tmp_path: Path, name: str, fixture: str) -> None:
    tmp_path.chmod(0o700)
    result = _invoke(tmp_path, name)
    if os.name != "posix":
        assert result.returncode == 1 and result.stdout == result.stderr == b""
        assert not list(tmp_path.iterdir())
        return
    assert result.returncode == 0 and result.stderr == b""
    assert result.stdout == f"{name} OK\n".encode()
    assert list(tmp_path.iterdir()) == [tmp_path / fixture]
    assert (tmp_path / fixture).read_bytes() == b"malformed"
    assert (tmp_path / fixture).stat().st_mode & 0o077 == 0


@pytest.mark.parametrize("args", [(), ("../private",), ("catalog.lookup", "private")])
def test_reject_argument_drift(tmp_path: Path, args: tuple[str, ...]) -> None:
    tmp_path.chmod(0o700)
    result = _invoke(tmp_path, *args)
    assert result.returncode == 1 and result.stdout == result.stderr == b""
    assert not list(tmp_path.iterdir())


def test_reject_unsafe_directory(tmp_path: Path) -> None:
    tmp_path.chmod(0o755)
    result = _invoke(tmp_path, "catalog.lookup")
    assert result.returncode == 1 and result.stdout == result.stderr == b""
    assert not list(tmp_path.iterdir())
    tmp_path.chmod(0o700)
    fixture = tmp_path / "catalog.csv"
    fixture.write_bytes(b"private")
    result = _invoke(tmp_path, "catalog.lookup")
    assert result.returncode == 1 and result.stdout == result.stderr == b""
    assert fixture.read_bytes() == b"private"


@pytest.mark.parametrize(
    "drift", ["declaration", "type", "miss", "accepted", "error", "write"]
)
def test_detect_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, drift: str
) -> None:
    tmp_path.chmod(0o700)
    monkeypatch.chdir(tmp_path)
    ops = local.local_operations(tmp_path)
    original = ops[1].handler
    calls = []

    def changed(args: dict[str, str], credential: str | None) -> object:
        calls.append(args)
        if drift == "type":
            return {"id": "a", "stock": 1}
        if drift == "miss" and args["id"] == "A":
            return {}
        try:
            result = original(args, credential)
        except ConnectError as exc:
            if drift == "accepted":
                return None
            if drift == "error":
                raise ConnectError("other") from exc
            raise
        if drift == "write":
            (tmp_path / "records.json").write_bytes(b"changed")
        return result

    ops[1] = replace(ops[1], handler=changed)
    if drift == "declaration":
        ops[0] = replace(ops[0], approval=True)
    monkeypatch.setattr(local, "local_operations", lambda directory: ops)
    with pytest.raises((ValueError, ConnectError)):
        _connect_probe._probe("records.lookup")
    if drift == "declaration" or os.name != "posix":
        assert not calls and not list(tmp_path.iterdir())
    else:
        assert calls
