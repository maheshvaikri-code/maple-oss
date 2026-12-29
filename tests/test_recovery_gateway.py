"""Exercise isolated workers without a database or external network."""

import os
import subprocess
import sys
from unittest.mock import Mock

import pytest

from tools._studio_channel import Channel
from tools._studio_gateway import WORKER, _acquire, local_workers
from tools._studio_leases import Busy
from tools._studio_residents import _attach


def test_busy_has_a_deadline() -> None:
    life = Mock()
    life.acquire.side_effect = Busy()
    with pytest.raises(TimeoutError):
        _acquire(life, "owner", "token", 0)
    life.acquire.side_effect = ValueError("revoked")
    with pytest.raises(ValueError, match="revoked"):
        _acquire(life, "owner", "token", 5)


def test_isolation_and_drain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAPLE_PG_PASSWORD", "synthetic")
    if os.name != "posix":
        with pytest.raises(ValueError), local_workers():
            pytest.fail("unsupported platform")
        return
    with local_workers() as workers:
        for host, process in workers.items():
            assert process.stdin and process.stdout
            channel = Channel(host, process.stdout, process.stdin)
            session = _attach(host, channel)
            with session.resources:
                assert session.dispatch("double", 999)
                assert session.dispatch("square", 10)
                assert not channel("wrong", "square", 10)
            assert not session.sender.running and not session.worker.running
    assert all(p.returncode == 0 for p in workers.values())


@pytest.mark.skipif(os.name != "posix", reason="isolated POSIX worker")
def test_credential_contamination_refused() -> None:
    child = subprocess.run(
        [sys.executable, "-I", "-B", "-S", "-c", WORKER],
        env={"MAPLE_PG_PASSWORD": "synthetic"},
        input=b"",
        capture_output=True,
        timeout=3,
    )
    assert child.returncode == 78
    assert child.stdout == child.stderr == b""


@pytest.mark.parametrize("outcome", [2, Busy(), ValueError("revoked")])
def test_delayed_busy_uses_one_fresh_authority_check(
    monkeypatch: pytest.MonkeyPatch, outcome: int | Exception
) -> None:
    from tools import _studio_gateway as gateway

    now = 0.0

    def acquire(*args: object) -> int:
        nonlocal now
        if now == 0:
            # A pre-expiry observation arrives after the local polling budget.
            now = 6.1
            raise Busy()
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    life = Mock()
    life.acquire.side_effect = acquire
    monkeypatch.setattr(gateway, "monotonic", lambda: now)
    monkeypatch.setattr(gateway, "sleep", lambda _: pytest.fail("late sleep"))
    if isinstance(outcome, Busy):
        with pytest.raises(TimeoutError):
            _acquire(life, "owner", "token", 6)
    elif isinstance(outcome, ValueError):
        with pytest.raises(ValueError, match="revoked"):
            _acquire(life, "owner", "token", 6)
    else:
        assert _acquire(life, "owner", "token", 6) == 2
    assert life.acquire.call_count == 2
    for call in life.acquire.call_args_list:
        assert call.args == ("owner", "token", "embedded", 5)
