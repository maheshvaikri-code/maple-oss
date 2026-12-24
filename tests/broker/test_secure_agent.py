"""Offline boundaries for the opt-in Agent bridge."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from maple.agent.agent import Agent
from maple.agent.config import Config, PerformanceConfig, SecurityConfig
from maple.broker import _secure_agent as bridge
from maple.broker.secure_nats import Link, SecureNats
from maple.core.message import Message
from maple.durable import Database, DurableError, Registry
from maple.error.types import SecurityError
from maple.security.separation import SeparationOfDutiesPolicy

URL = "nats://localhost:4222"
CAP = "echo@1"


def config() -> Config:
    return Config("alpha", URL, [CAP])


@pytest.fixture
def broker(tmp_path: Path) -> Any:
    channel = SecureNats(
        "alpha",
        [Link("alpha", dest, "work") for dest in ("beta", "gamma", "other")]
        + [Link("alpha", "beta", "again")],
        SeparationOfDutiesPolicy().allow("alpha", "beta", "gamma"),
        url="tls://localhost:4222",
        ca_file=tmp_path,
        cert_file=tmp_path,
        key_file=tmp_path,
    )
    authority = Registry(Database("alpha", "lab"), "lab")
    return bridge.SecureAgentBroker(channel, authority, CAP)


@pytest.mark.parametrize(
    "field,value",
    [
        ("agent_id", "other"),
        ("capabilities", ["different"]),
        ("broker_url", "memory://local"),
        ("security", SecurityConfig("none", "", strict_link_policy=True)),
        ("performance", PerformanceConfig(max_queue_size=1)),
    ],
)
def test_conflicting_controls_rejected(broker: Any, field: str, value: Any) -> None:
    cfg = config()
    setattr(cfg, field, value)
    with pytest.raises(SecurityError):
        Agent(cfg, broker=broker)


def test_login_mismatch_rejected(broker: Any) -> None:
    with pytest.raises(SecurityError):
        bridge.SecureAgentBroker(
            broker._channel, Registry(Database("beta", "lab"), "lab"), CAP
        )


def test_lifecycle_and_discovery(broker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    ready = threading.Event()
    withdrawn = threading.Event()
    closed = threading.Event()
    renewed = threading.Event()
    live = {"alpha", "beta", "gamma", "other"}

    async def enter(self: SecureNats) -> SecureNats:
        ready.set()
        return self

    async def exit_session(*args: Any) -> None:
        closed.set()

    def register(self: Registry, name: str, caps: list[str]) -> str:
        assert ready.is_set() and name == "alpha" and caps == [CAP]
        return "instance"

    def route(reg: Registry, name: str, token: str, peer: str, capability: str) -> bool:
        assert (name, token, capability) == ("alpha", "instance", CAP)
        return peer in live

    monkeypatch.setattr(SecureNats, "__aenter__", enter)
    monkeypatch.setattr(SecureNats, "__aexit__", exit_session)
    monkeypatch.setattr(SecureNats, "_client", Mock(return_value=AsyncMock()))
    monkeypatch.setattr(Registry, "register", register)
    monkeypatch.setattr(Registry, "renew", lambda *args: renewed.set())
    monkeypatch.setattr(Registry, "withdraw", lambda *args: withdrawn.set())
    monkeypatch.setattr(bridge, "_route_live", route)
    monkeypatch.setattr(bridge, "_RENEW_SECONDS", 0.01)
    agent = Agent(config(), broker=broker)
    with pytest.raises(SecurityError):
        Agent(config(), broker=broker)
    agent.start()
    try:
        assert renewed.wait(2)
        assert agent.registry is not Agent._shared_registry
        assert broker.discover() == ("beta", "gamma")
        assert agent.publish("foo", Message("PING")).is_err()
        assert agent.subscribe("foo").is_err()
        assert agent.send(Message("PING", receiver="beta")).is_err()
        assert agent.send(Message("PING", receiver="beta").with_link("work")).is_ok()
        live.remove("beta")
        assert broker.discover() == ("gamma",)
        assert agent.send(Message("PING", receiver="beta").with_link("work")).is_err()
        monkeypatch.setattr(
            bridge,
            "_route_live",
            Mock(side_effect=DurableError("DATABASE_UNAVAILABLE")),
        )
        assert not broker.is_routable("gamma")
        assert agent.send(Message("PING", receiver="gamma").with_link("work")).is_err()
    finally:
        agent.stop()
    assert withdrawn.is_set() and closed.is_set()
    assert not broker.is_routable("gamma")
    with pytest.raises(SecurityError):
        agent.start()


@pytest.mark.parametrize("failed_at", ["connect", "register", "check"])
def test_startup_failure_keeps_agent_offline(
    broker: Any, monkeypatch: pytest.MonkeyPatch, failed_at: str
) -> None:
    enter = AsyncMock(
        side_effect=SecurityError("offline") if failed_at == "connect" else None
    )
    close = AsyncMock(return_value=None)
    register = Mock(
        return_value="instance",
        side_effect=DurableError("AGENT_BUSY") if failed_at == "register" else None,
    )
    withdraw = Mock()
    monkeypatch.setattr(SecureNats, "__aenter__", enter)
    monkeypatch.setattr(SecureNats, "__aexit__", close)
    monkeypatch.setattr(SecureNats, "_client", Mock())
    monkeypatch.setattr(Registry, "register", register)
    monkeypatch.setattr(Registry, "withdraw", withdraw)
    monkeypatch.setattr(bridge, "_route_live", Mock(return_value=False))
    agent = Agent(config(), broker=broker)
    with pytest.raises((SecurityError, DurableError)):
        agent.start()
    assert not agent.running and broker.discover() == ()
    assert not broker._thread.is_alive()
    assert register.called == close.called == (failed_at != "connect")
    assert withdraw.called == (failed_at == "check")


def test_lost_registration_ends_session(
    broker: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed = threading.Event()

    async def close(*args: Any) -> None:
        closed.set()

    monkeypatch.setattr(SecureNats, "__aenter__", AsyncMock())
    monkeypatch.setattr(SecureNats, "__aexit__", close)
    monkeypatch.setattr(SecureNats, "_client", Mock())
    monkeypatch.setattr(Registry, "register", Mock(return_value="instance"))
    monkeypatch.setattr(
        Registry, "renew", Mock(side_effect=DurableError("STALE_AGENT"))
    )
    monkeypatch.setattr(
        Registry, "withdraw", Mock(side_effect=DurableError("STALE_AGENT"))
    )
    monkeypatch.setattr(bridge, "_route_live", Mock(return_value=True))
    monkeypatch.setattr(bridge, "_RENEW_SECONDS", 0.01)
    agent = Agent(config(), broker=broker)
    agent.start()
    try:
        assert closed.wait(2)
        assert not broker.is_routable("beta")
        assert agent.send(Message("PING", receiver="beta").with_link("work")).is_err()
    finally:
        agent.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("count,kind", [(128, "PING"), (0, "PING\nOTHER")])
async def test_unsafe_admission_refused(broker: Any, count: int, kind: str) -> None:
    agent = Agent(config(), broker=broker)
    for _ in range(count):
        agent._handle_message(Message("PING", receiver="alpha"))
    link = Link("beta", "alpha", "reply")

    async def receive(_: Link) -> Message:
        broker._closed.set()
        return Message(kind, sender="beta", receiver="alpha").with_link("reply")

    broker._channel.receive = receive
    broker._live = AsyncMock(return_value=True)
    await broker._receive(link, agent._handle_message)
    assert broker.get_statistics() == {"delivered": 0, "refused": 1}
    assert agent.message_queue.qsize() == agent.messages_received == count
