"""Single-flight MAPLE agents for pure arithmetic on trusted POSIX hosts."""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from threading import Condition

from maple import Agent, Config
from maple.broker.broker import MessageBroker
from maple.core.message import Message
from tools._studio_channel import SCRIPT, Channel
from tools._studio_placement import _name
from tools._studio_slot import _validate
from tools._studio_workers import _close, _commands

_MAX_STARTS = 3


def _release(scope: str) -> None:
    # Agent.stop disconnects the last subscriber but the singleton cache
    # otherwise retains every retired private scope for the process lifetime.
    with MessageBroker._scopes_lock:
        MessageBroker._scopes.pop(scope, None)


@dataclass
class _Session:
    resources: ExitStack
    sender: Agent
    worker: Agent

    def dispatch(self, skill: str, value: int) -> bool:
        if not self.sender.running or not self.worker.running:
            return False
        request = Message(
            "SCHEDULE",
            receiver=self.worker.agent_id,
            payload=dict(skill=skill, value=value),
        )
        response = self.sender.request(request, timeout="5s")
        if response.is_err():
            return False
        reply = response.unwrap()
        return (
            reply.message_type == "VERIFIED"
            and reply.sender == self.worker.agent_id
            and reply.payload.get("ok") is True
        )


def _start(host: str, command: list[str]) -> _Session:
    with ExitStack() as stack:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin"},
        )
        stack.callback(_close, process)
        if process.stdout is None or process.stdin is None:
            raise RuntimeError("Missing resident pipe")
        channel = Channel(host, process.stdout, process.stdin)
        session = _attach(host, channel)
        stack.callback(session.resources.close)
        return _Session(stack.pop_all(), session.sender, session.worker)


def _attach(host: str, channel: Channel) -> _Session:
    """Attach a MAPLE agent pair to an externally supervised worker."""
    with ExitStack() as stack:
        scope = "memory://resident-" + secrets.token_hex(16)
        stack.callback(_release, scope)
        sender = Agent(Config(agent_id="controller", broker_url=scope))
        stack.callback(sender.stop)
        worker = Agent(Config(agent_id="slot-" + host, broker_url=scope))
        stack.callback(worker.stop)

        @sender.handler("VERIFIED")
        def received(message: Message) -> None:
            # Agent.request owns the temporary correlated subscription.
            return None

        @worker.handler("SCHEDULE")
        def handle(message: Message) -> Message:
            task = message.payload
            ok = channel(host, task["skill"], task["value"])
            return Message("VERIFIED", payload={"ok": ok})

        worker.start()
        sender.start()
        return _Session(stack.pop_all(), sender, worker)


class Residents:
    """One-shot context. Concurrent calls on distinct hosts are independent.

    The condition protects lifecycle and counters. A busy host is owned by
    its caller through retirement. Only the controller may retry lost work.
    """

    def __init__(self, hosts: list[str], directory: Path | None = None) -> None:
        if type(hosts) is not list or not 1 <= len(hosts) <= 16:
            raise ValueError("Expected 1 to 16 resident hosts")
        for host in hosts:
            _name(host)
        if len(set(hosts)) != len(hosts):
            raise ValueError("Duplicate resident host")
        if os.name != "posix":
            raise ValueError("Studio residents require POSIX pipes")
        self._directory = directory
        self._binding = "local" if directory is None else _commands(directory, hosts)[1]
        self._starts = dict.fromkeys(hosts, 0)
        self._sessions: dict[str, _Session] = {}
        self._busy: set[str] = set()
        self._condition = Condition()
        self._entered = False
        self._closed = False

    @property
    def binding(self) -> str:
        return self._binding

    def __enter__(self) -> Residents:
        with self._condition:
            if self._entered or self._closed:
                raise RuntimeError("Resident context cannot be reused")
            self._entered = True
        return self

    def __exit__(self, *exc: object) -> None:
        with ExitStack() as stack, self._condition:
            self._closed = True
            self._condition.wait_for(lambda: not self._busy)
            for session in self._sessions.values():
                stack.callback(session.resources.close)
            self._sessions.clear()

    def stats(self) -> dict[str, int]:
        """Count all provisioning attempts, including failed starts."""
        with self._condition:
            return dict(
                starts=sum(self._starts.values()),
                restarts=sum(max(n - 1, 0) for n in self._starts.values()),
                active=len(self._sessions),
            )

    def _command(self, host: str) -> list[str]:
        if self._directory is None:
            return [sys.executable, "-I", "-B", "-S", "-u", "-c", SCRIPT]
        commands, binding = _commands(self._directory, list(self._starts))
        if binding != self.binding:
            raise ValueError("Resident roster changed")
        return commands[host]

    def __call__(self, host: str, skill: str, value: int) -> bool:
        _validate(skill, value)
        with self._condition:
            if (
                not self._entered
                or self._closed
                or type(host) is not str
                or host not in self._starts
                or host in self._busy
            ):
                return False
            session = self._sessions.get(host)
            if session is None:
                if self._starts[host] >= _MAX_STARTS:
                    return False
                self._starts[host] += 1
            self._busy.add(host)
        ok = False
        try:
            if session is None:
                session = _start(host, self._command(host))
                with self._condition:
                    self._sessions[host] = session
            ok = session.dispatch(skill, value)
            return ok
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
            return False
        finally:
            try:
                if session is not None and not ok:
                    with self._condition:
                        self._sessions.pop(host, None)
                    session.resources.close()
            finally:
                with self._condition:
                    self._busy.remove(host)
                    self._condition.notify_all()
