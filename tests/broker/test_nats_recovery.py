"""Offline NATS queue recovery and shutdown checks (ADR-170)."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, patch

import pytest

from maple.agent.config import Config, PerformanceConfig
from maple.broker.nats_broker import NATSBroker
from maple.core.message import Message
from maple.error.types import BrokerOverflowError


@pytest.fixture
def broker(monkeypatch: pytest.MonkeyPatch) -> NATSBroker:
    # All clients are injected, including on installs without the NATS extra.
    monkeypatch.setattr("maple.broker.nats_broker.NATS_AVAILABLE", True)
    return NATSBroker(
        Config(
            agent_id="one",
            broker_url="nats://localhost:4222",
            performance=PerformanceConfig(max_queue_size=2),
        )
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("interrupt", ["cancel", "disconnect"])
async def test_interrupted_drain_preserves_capacity_and_fifo(
    broker: NATSBroker, interrupt: str
) -> None:
    started, release = asyncio.Event(), asyncio.Event()
    attempts: list[int] = []
    client = AsyncMock(is_connected=False)

    async def publish(subject: str, wire: bytes) -> None:
        attempts.append(json.loads(wire)["payload"]["seq"])
        if len(attempts) == 1:
            started.set()
            await release.wait()
            client.is_connected = False
            raise ConnectionResetError

    client.publish.side_effect = publish
    broker.nc = client
    broker.running = True
    first, second, excess = (
        Message(message_type="PING", receiver="two", payload={"seq": seq})
        for seq in range(3)
    )
    await broker.send(first)
    await broker.send(second)
    client.is_connected = True
    drain = asyncio.create_task(broker._reconnected_callback())
    try:
        await asyncio.wait_for(started.wait(), 1)
        await asyncio.wait_for(broker._reconnected_callback(), 1)
        assert attempts == [0]
    finally:
        if interrupt == "cancel":
            drain.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(drain, 1)
        else:
            release.set()
            await asyncio.wait_for(drain, 1)

    client.is_connected = False
    with pytest.raises(BrokerOverflowError) as refusal:
        await broker.send(excess)
    assert refusal.value.error["errorType"] == "QUEUE_FULL"
    assert broker.get_statistics()["delivered"] == 0

    client.is_connected = True
    await broker._reconnected_callback()
    await broker._reconnected_callback()
    assert attempts == [0, 0, 1]
    assert broker.get_statistics()["delivered"] == 2
    assert broker.get_statistics()["refused"] == 1
    assert broker.get_statistics()["undeliverable"] == 0


@pytest.mark.asyncio
async def test_shutdown_during_reconnect_closes_client(broker: NATSBroker) -> None:
    client = AsyncMock(is_connected=False, is_reconnecting=True, is_closed=False)
    broker.nc = client
    broker.running = True
    await broker.send(Message(message_type="PING", receiver="two"))
    await broker.disconnect()
    client.close.assert_awaited_once()
    client.is_connected = True
    await broker._reconnected_callback()
    client.publish.assert_not_awaited()


@pytest.mark.asyncio
async def test_fresh_connection_replays_subscription(broker: NATSBroker) -> None:
    old, new = (AsyncMock(is_connected=True, max_payload=1024**2) for _ in range(2))
    with patch("maple.broker.nats_broker.NATS", side_effect=[old, new]):
        assert (await broker.subscribe("two", lambda _: None)).is_ok()
        for client in (old, new):
            try:
                assert (await broker.connect()).is_ok()
                subjects = [call.args[0] for call in client.subscribe.await_args_list]
                assert subjects.count("maple.agent.two") == 1
            finally:
                await broker.disconnect()


@pytest.mark.asyncio
@pytest.mark.parametrize("interrupt", ["failure", "cancel"])
async def test_incomplete_replay_preserves_queue(
    broker: NATSBroker, interrupt: str
) -> None:
    broken, fresh = (
        AsyncMock(is_connected=True, max_payload=1024**2) for _ in range(2)
    )
    started, release = asyncio.Event(), asyncio.Event()

    async def subscribe(subject: str, cb: object) -> AsyncMock:
        if subject == "maple.agent.two":
            started.set()
            await release.wait()
            raise ConnectionResetError()
        return AsyncMock()

    broken.subscribe.side_effect = subscribe
    with patch("maple.broker.nats_broker.NATS", side_effect=[broken, fresh]):
        await broker.subscribe("two", lambda _: None)
        await broker.send(Message(message_type="PING", receiver="two"))
        task = asyncio.create_task(broker.connect())
        try:
            await asyncio.wait_for(started.wait(), 1)
            await broker.send(Message(message_type="PING", receiver="two"))
            if interrupt == "cancel":
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                release.set()
                assert (await task).is_err()
            assert not broker.running
            broken.close.assert_awaited_once()
            broken.publish.assert_not_awaited()
            assert broker.get_statistics()["delivered"] == 0
            assert (await broker.connect()).is_ok()
            assert broker.get_statistics()["delivered"] == 2
        finally:
            release.set()
            await broker.disconnect()


@pytest.mark.asyncio
async def test_connect_reports_only_live_client(broker: NATSBroker) -> None:
    old, fresh = (AsyncMock(is_connected=True, max_payload=1024**2) for _ in range(2))
    with patch("maple.broker.nats_broker.NATS", side_effect=[old, fresh]):
        try:
            assert (await broker.connect()).is_ok()
            assert (await broker.connect()).is_ok()
            assert broker.nc is old
            old.is_connected = False
            old.is_closed = False
            assert (await broker.connect()).is_err()
            assert broker.nc is old
            old.is_closed = True
            assert (await broker.connect()).is_ok()
            assert broker.nc is fresh
        finally:
            await broker.disconnect()


def test_sync_connect_during_reconnect(broker: NATSBroker) -> None:
    from maple.broker.nats_broker import NATSBrokerSync

    client = AsyncMock(is_connected=True, is_closed=False, max_payload=1024**2)
    with patch("maple.broker.nats_broker.NATS", return_value=client):
        wrapper = NATSBrokerSync(Config(agent_id="sync", broker_url="nats://localhost"))
        try:
            assert wrapper.connect().is_ok()
            client.is_connected = False
            assert wrapper.connect().is_err()
            client.connect.assert_awaited_once()
        finally:
            wrapper.disconnect()
