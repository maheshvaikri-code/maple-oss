"""Real local resident agents and subprocesses. Never dial an SSH endpoint."""

from __future__ import annotations

import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import patch

import pytest

from maple import Agent
from maple.broker.broker import MessageBroker
from tools._studio_channel import Channel
from tools._studio_residents import Residents


def _assert_unsupported(hosts: list[str], directory: Path | None = None) -> None:
    with patch("tools._studio_residents._commands") as commands, patch(
        "subprocess.Popen"
    ) as launch, patch.object(Agent, "start") as start:
        with pytest.raises(ValueError, match="POSIX pipes"):
            Residents(hosts, directory)
        commands.assert_not_called()
        launch.assert_not_called()
        start.assert_not_called()


def test_windows_refuses_before_roster_or_launch(tmp_path: Path) -> None:
    with patch("tools._studio_residents.os") as platform:
        platform.name = "nt"
        _assert_unsupported(["east"])
        _assert_unsupported(["east"], tmp_path)


def test_reuse_loss_restart_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    if os.name != "posix":
        return _assert_unsupported(["east"])
    processes: list[subprocess.Popen[bytes]] = []
    agents: list[Agent] = []
    popen, start = subprocess.Popen, Agent.start

    def launch(
        command: list[str], *, stdin: int, stdout: int, stderr: int, env: dict[str, str]
    ) -> subprocess.Popen[bytes]:
        process = popen(command, stdin=stdin, stdout=stdout, stderr=stderr, env=env)
        processes.append(process)
        return process

    def record(agent: Agent) -> None:
        agents.append(agent)
        start(agent)

    monkeypatch.setattr(subprocess, "Popen", launch)
    monkeypatch.setattr(Agent, "start", record)
    with Residents(["east"]) as pool:
        assert pool.binding == "local"
        assert not pool("west", "double", 4)
        with pytest.raises(ValueError):
            pool("east", "double", True)
        assert pool.stats() == dict(starts=0, restarts=0, active=0)
        assert pool("east", "double", 0)
        assert pool("east", "square", 999)
        assert len(processes) == 1 and len(agents) == 2
        assert all(agent.running for agent in agents)
        processes[0].kill()
        processes[0].wait(timeout=2)
        assert not pool("east", "double", 4)
        assert pool.stats() == dict(starts=1, restarts=0, active=0)
        assert not any(agent.running for agent in agents)
        assert pool("east", "square", 9)
        assert pool.stats() == dict(starts=2, restarts=1, active=1)
    assert not pool("east", "square", 9)
    assert pool.stats()["active"] == 0
    assert len(processes) == 2
    for process in processes:
        assert process.poll() is not None
        assert process.stdin and process.stdin.closed
        assert process.stdout and process.stdout.closed
    for agent in agents:
        assert not agent.running
        assert agent.handler_thread and not agent.handler_thread.is_alive()
        assert agent.config.broker_url not in MessageBroker._scopes


def test_provision_failure_is_bounded() -> None:
    if os.name != "posix":
        return _assert_unsupported(["east"])
    with Residents(["east"]) as pool, patch(
        "subprocess.Popen", side_effect=OSError
    ) as launch:
        for _ in range(6):
            assert not pool("east", "square", 3)
        assert launch.call_count == 3
        assert pool.stats() == dict(starts=3, restarts=2, active=0)


def test_single_flight_is_per_host(monkeypatch: pytest.MonkeyPatch) -> None:
    if os.name != "posix":
        return _assert_unsupported(["east", "west"])
    entered, release = Event(), Event()
    exchange = Channel.__call__

    def delayed(channel: Channel, host: str, skill: str, value: int) -> bool:
        if host == "east":
            entered.set()
            if not release.wait(4):
                return False
        return exchange(channel, host, skill, value)

    monkeypatch.setattr(Channel, "__call__", delayed)
    with Residents(["east", "west"]) as pool, ThreadPoolExecutor(1) as executor:
        task = executor.submit(pool, "east", "square", 3)
        try:
            assert entered.wait(2)
            assert not pool("east", "square", 4)
            assert pool("west", "square", 4)
        finally:
            release.set()
        assert task.result(timeout=2)
        assert pool.stats() == dict(starts=2, restarts=0, active=2)


def test_roster_change_prevents_launch(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    for name, data in (
        ("identity", "test"),
        ("known_hosts", "east ssh-ed25519 one"),
        ("hosts.json", '{"east":{"user":"worker","address":"127.0.0.1","port":22}}'),
    ):
        path = tmp_path / name
        path.touch(mode=0o600)
        path.write_text(data)
    if os.name != "posix":
        return _assert_unsupported(["east"], tmp_path)
    with Residents(["east"], tmp_path) as pool, patch("subprocess.Popen") as launch:
        assert pool.binding.startswith("ssh-")
        (tmp_path / "known_hosts").write_text("east ssh-ed25519 two")
        assert not pool("east", "square", 3)
        launch.assert_not_called()


@pytest.mark.parametrize("hosts", [[], ["east", "east"], ["-bad"], ["a"] * 17])
def test_invalid_hosts(hosts: list[str]) -> None:
    with pytest.raises(ValueError):
        Residents(hosts)


def test_agent_loss_fails_once_before_replacement() -> None:
    if os.name != "posix":
        return _assert_unsupported(["east"])
    with Residents(["east"]) as pool:
        assert pool("east", "square", 2)
        pool._sessions["east"].worker.stop()
        assert not pool("east", "square", 2)
        assert pool.stats() == dict(starts=1, restarts=0, active=0)
        assert pool("east", "square", 3)
        assert pool.stats() == dict(starts=2, restarts=1, active=1)
    with pytest.raises(RuntimeError):
        with pool:
            pytest.fail("closed context reopened")
