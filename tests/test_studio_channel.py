"""Exercise the private pinned-channel protocol on local POSIX pipes."""

from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from time import monotonic
from typing import Iterator

import pytest

from tools._studio_channel import SCRIPT, Channel

pytestmark = pytest.mark.skipif(os.name != "posix", reason="requires POSIX pipes")
_PYTHON = [sys.executable, "-I", "-B", "-S", "-c"]


@contextmanager
def worker(script: str = SCRIPT, timeout: float = 3) -> Iterator[Channel]:
    with subprocess.Popen(
        [*_PYTHON, script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={}
    ) as process:
        assert process.stdin and process.stdout
        try:
            yield Channel("oak", process.stdout, process.stdin, timeout)
        finally:
            process.kill()
            process.wait(timeout=3)


@pytest.mark.parametrize(
    "line",
    [
        b'{"skill":"square","value":3}\n',
        b'{"nonce":"bad","skill":"square","value":3}\n',
        b'{"nonce":"%s","skill":"square","value":true}\n',
        b'{"nonce":"%s","skill":"square","value":3.0}\n',
        b'{"nonce":"%s","skill":"square","value":3,"value":4}\n',
        b'{"nonce":"%s","skill":"square","value":3,"extra":1}\n',
        b'{"nonce":"%s","skill":"square","value":-1}\n',
        b'{"nonce":"%s","skill":"double","value":1000}\n',
        b'{"nonce":"%s","skill":"exec","value":3}\n',
        b'{"nonce":"%s","skill":"double","value":3}',
        b'{"nonce":"%s","skill":"double","value":3}' + b" " * 128 + b"\n",
        b"[]\n",
        b"\xff\n",
    ],
)
def test_worker_stops_on_invalid_request(line: bytes) -> None:
    result = subprocess.run(
        [*_PYTHON, SCRIPT],
        input=line.replace(b"%s", b"a" * 32),
        capture_output=True,
        timeout=3,
        env={},
    )
    assert result.returncode == 2
    assert result.stdout == result.stderr == b""


def test_wrong_host_and_invalid_task_write_nothing() -> None:
    with worker() as channel:
        assert not channel("elm", "double", 4)
        for skill, value in [
            ("exec", 1),
            ("square", -1),
            ("double", 1000),
            ("double", True),
        ]:
            with pytest.raises(ValueError):
                channel("oak", skill, value)
        assert channel("oak", "square", 999)
        assert channel("oak", "double", 0)


def test_concurrent_calls_share_a_serial_stream() -> None:
    with worker() as channel, ThreadPoolExecutor(max_workers=8) as pool:
        calls = [pool.submit(channel, "oak", "double", n) for n in range(32)]
        assert all(call.result() for call in calls)


_READ = """
import json, sys
def answer():
    nonce = json.loads(sys.stdin.readline())["nonce"]
    return json.dumps({"nonce": nonce, "result": 1}, separators=(",", ":"))
reply = answer()
"""


@pytest.mark.parametrize(
    "script",
    [
        "sys.exit(0)",
        "print('broken', flush=True)",
        "print(reply.replace(':1}', ':2}'), flush=True)",
        "print(reply.replace(':1}', ':true}'), flush=True)",
        """print(reply.replace(':1}', ':1,"result":1}'), flush=True)""",
        "print(' ' * 200 + reply, flush=True)",
        "print(reply, end='', flush=True); sys.exit(0)",
    ],
)
def test_bad_reply_permanently_breaks_channel(script: str) -> None:
    with worker(_READ + script + "\nprint(answer(), flush=True)") as channel:
        assert not channel("oak", "square", 1)
        assert not channel("oak", "square", 1)


def test_replayed_answer_for_same_task_fails() -> None:
    with worker(
        _READ + "print(reply, flush=True)\nanswer()\nprint(reply, flush=True)"
    ) as channel:
        assert channel("oak", "square", 1)
        assert not channel("oak", "square", 1)


def test_partial_frame_cannot_block_reader() -> None:
    with worker(_READ + "print('{', end='', flush=True)\nanswer()", 0.1) as channel:
        start = monotonic()
        assert not channel("oak", "square", 1)
        assert monotonic() - start < 2
        assert not channel("oak", "square", 1)


def test_lock_timeout_disables_future_dispatch() -> None:
    with worker(timeout=0.05) as channel:
        with channel._lock:
            assert not channel("oak", "double", 1)
        assert not channel("oak", "double", 1)


@pytest.mark.parametrize("timeout", [0, -1, float("inf"), float("nan"), True])
def test_invalid_timeout_rejected_before_use(timeout: float) -> None:
    with pytest.raises(ValueError):
        with worker(timeout=timeout):
            pytest.fail("invalid timeout accepted")
