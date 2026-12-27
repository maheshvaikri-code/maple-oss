"""Synthetic slot protocol and local child lifecycle."""

from __future__ import annotations

import subprocess
import sys
from unittest.mock import patch

import pytest

from tools import _studio_slot as slot


@pytest.mark.parametrize(
    "skill,value",
    [
        ("other", 1),
        ("square", -1),
        ("double", 1000),
        ("double", True),
        ("square", 1.0),
        (None, 1),
    ],
)
def test_invalid_before_launch(skill: str, value: int) -> None:
    with patch.object(subprocess, "Popen") as launch:
        with pytest.raises(ValueError):
            slot.run_slot(skill, value)
        launch.assert_not_called()


def worker(data: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", "-c", slot.SCRIPT],
        env={},
        input=data,
        capture_output=True,
        timeout=3,
    )


@pytest.mark.parametrize(
    "line",
    [
        b'{"skill":"square","value":true}\n',
        b'{"skill":"square","value":4.0}\n',
        b'{"skill":"square","value":1000}\n',
        b'{"skill":"double","value":-1}\n',
        b'{"skill":"other","value":4}\n',
        b'{"skill":"square","value":4,"extra":1}\n',
        b'{"skill":"square","value":4,"value":5}\n',
        b'{"skill":"square","value":4}',
        b'{"skill":"square","value":4}' + b" " * 256 + b"\n",
        b"[]\n",
        b"\xff\n",
        b"\n",
    ],
)
def test_worker_rejects_bad_frame_and_stops(line: bytes) -> None:
    result = worker(
        line + (b'{"skill":"double","value":2}\n' if line.endswith(b"\n") else b"")
    )
    assert result.returncode != 0
    assert result.stdout == result.stderr == b""


def test_worker_repeats_until_eof() -> None:
    result = worker(b'{"skill":"square","value":999}\n{"value":0,"skill":"double"}\n')
    assert result.returncode == 0
    assert result.stdout == b"998001\n0\n"


@pytest.mark.parametrize(
    "line",
    [
        b"",
        b"15\n",
        b"16",
        b"16\r\n",
        b"016\n",
        b"16\n0\n",
        b"16\n " * 100,
        b"\xff\n",
        bytearray(b"16\n"),
    ],
)
def test_verify_rejects_noncanonical_or_wrong_answer(line: bytes) -> None:
    assert not slot.verify("square", 4, line)


def test_fresh_isolated_process_per_task() -> None:
    with patch.object(subprocess, "Popen", wraps=subprocess.Popen) as launch:
        assert slot.run_slot("square", 0)
        assert slot.run_slot("double", 999)
        assert launch.call_count == 2
        for call in launch.call_args_list:
            assert call.args[0] == [sys.executable, "-I", "-B", "-S", "-c", slot.SCRIPT]
            assert call.kwargs["env"] == {}
            assert not call.kwargs.get("shell")


@pytest.mark.parametrize(
    "script",
    [
        "print(15)",
        "print(16); raise SystemExit(1)",
        "import sys; print(16); print('error', file=sys.stderr)",
        "print('0' * 1024)",
    ],
)
def test_bad_process_result_fails_closed(
    monkeypatch: pytest.MonkeyPatch, script: str
) -> None:
    monkeypatch.setattr(slot, "SCRIPT", script)
    assert not slot.run_slot("square", 4)


def test_launch_failure() -> None:
    with patch.object(subprocess, "Popen", side_effect=OSError):
        assert not slot.run_slot("square", 4)


def test_timeout_reaps_child(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(slot, "_TIMEOUT_SECONDS", 0.1)
    with subprocess.Popen(
        [sys.executable, "-I", "-B", "-S", "-c", "import time; time.sleep(30)"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child, patch.object(subprocess, "Popen", return_value=child):
        assert not slot.run_slot("square", 4)
        assert child.returncode is not None and child.returncode != 0
