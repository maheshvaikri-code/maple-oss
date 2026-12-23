"""Offline tests for NATS configuration and fail-closed transport behavior."""

import pytest

from maple.agent.config import Config, PerformanceConfig
from maple.broker.nats_broker import NATS_AVAILABLE, NATSBroker, NATSConfig
from maple.core.message import Message
from maple.error.types import BrokerOverflowError


def test_nats_config_supplies_bounded_defaults() -> None:
    config = NATSConfig()

    assert config.servers == ["nats://localhost:4222"]
    assert config.client_id is not None
    assert config.client_id.startswith("maple-")


@pytest.mark.skipif(not NATS_AVAILABLE, reason="nats-py is not installed")
@pytest.mark.asyncio
async def test_nats_send_queues_until_capacity_before_connection() -> None:
    broker = NATSBroker(
        Config(
            agent_id="agent-a",
            broker_url="nats://localhost:4222",
            performance=PerformanceConfig(max_queue_size=1),
        )
    )
    first = Message(message_type="TEST", sender="agent-a", receiver="agent-b")
    assert await broker.send(first) == str(first.message_id)
    with pytest.raises(BrokerOverflowError) as refusal:
        await broker.send(Message(message_type="TEST", receiver="agent-b"))
    assert refusal.value.error["errorType"] == "QUEUE_FULL"
    assert list(broker._outbound) == [first]
    assert broker.get_statistics()["delivered"] == 0
    assert broker.get_statistics()["refused"] == 1


@pytest.mark.skipif(not NATS_AVAILABLE, reason="nats-py is not installed")
@pytest.mark.asyncio
async def test_reconnect_drains_without_another_send():
    from unittest.mock import AsyncMock

    broker = NATSBroker(Config(agent_id="one", broker_url="nats://localhost:4222"))
    broker.running = True
    msg = Message(message_type="PING", receiver="two")
    await broker.send(msg)
    broker.nc = AsyncMock(is_connected=True)
    await broker._reconnected_callback()
    broker.nc.publish.assert_awaited_once()
    assert broker._outbound == []
    assert broker.get_statistics()["delivered"] == 1


@pytest.mark.skipif(not NATS_AVAILABLE, reason="nats-py is not installed")
@pytest.mark.asyncio
async def test_only_one_publisher_drains_during_backpressure():
    import asyncio
    import json
    from types import SimpleNamespace

    started, release = asyncio.Event(), asyncio.Event()
    sent = []

    async def publish(subject, wire):
        sent.append(json.loads(wire)["payload"]["seq"])
        started.set()
        await release.wait()

    broker = NATSBroker(
        Config(
            agent_id="one",
            broker_url="nats://localhost:4222",
            performance=PerformanceConfig(max_queue_size=2),
        )
    )
    broker.nc = SimpleNamespace(is_connected=True, publish=publish)
    broker.subscriptions["two"] = object()

    def message(index):
        return Message(message_type="PING", receiver="two", payload={"seq": index})

    first = asyncio.create_task(broker.send(message(1)))
    try:
        await asyncio.wait_for(started.wait(), 1)
        await asyncio.wait_for(broker.send(message(2)), 1)
        with pytest.raises(BrokerOverflowError):
            await broker.send(message(3))
    finally:
        release.set()
        await first
    assert sent == [1, 2]
    assert not broker._outbound
    assert broker.get_statistics()["delivered"] == 2


@pytest.mark.skipif(not NATS_AVAILABLE, reason="nats-py is not installed")
@pytest.mark.asyncio
async def test_permanent_wire_failure_isolated_and_transient_failure_retained():
    from unittest.mock import AsyncMock

    from nats.errors import BadSubjectError, MaxPayloadError

    broker = NATSBroker(Config(agent_id="one", broker_url="nats://localhost:4222"))
    bad = Message(message_type="PING", receiver="two", payload={"invalid": object()})
    too_large = Message(message_type="PING", receiver="two")
    invalid_subject = Message(message_type="PING", receiver="two")
    good = Message(message_type="PING", receiver="two")
    rejected = []
    broker.set_undeliverable_handler(lambda _, message: rejected.append(message))
    for message in (bad, too_large, invalid_subject, good):
        await broker.send(message)
    broker.nc = AsyncMock(is_connected=True)
    broker.nc.publish.side_effect = [
        MaxPayloadError(),
        BadSubjectError(),
        OSError(),
        None,
    ]
    await broker._drain_outbound()
    assert rejected == [bad, too_large, invalid_subject]
    assert broker._outbound == [good]
    await broker._drain_outbound()
    assert broker.get_statistics()["delivered"] == 1
    assert broker.get_statistics()["undeliverable"] == 3


@pytest.mark.skipif(not NATS_AVAILABLE, reason="nats-py is not installed")
@pytest.mark.asyncio
async def test_heartbeat_unblocks_full_queue_after_transient_error():
    import asyncio
    from unittest.mock import AsyncMock

    broker = NATSBroker(
        Config(
            agent_id="one",
            broker_url="nats://localhost:4222",
            performance=PerformanceConfig(max_queue_size=1),
        )
    )
    message = Message(message_type="PING", receiver="two")
    await broker.send(message)
    broker.nc = AsyncMock(is_connected=True)
    broker.nc.publish.side_effect = [OSError(), None]
    await broker._drain_outbound()
    assert broker._outbound == [message]
    broker.running = True
    broker.PRESENCE_HEARTBEAT_SECONDS = 0.01
    task = asyncio.create_task(broker._heartbeat_loop())
    try:
        for _ in range(100):
            if not broker._outbound:
                break
            await asyncio.sleep(0.01)
        assert not broker._outbound
        assert broker.get_statistics()["delivered"] == 1
    finally:
        broker.running = False
        await asyncio.wait_for(task, 1)


@pytest.mark.skipif(not NATS_AVAILABLE, reason="nats-py is not installed")
@pytest.mark.asyncio
@pytest.mark.parametrize("field", [{"priority": None}, {"timestamp": "yesterday"}])
async def test_malformed_header_cannot_block_a_valid_send(field):
    from unittest.mock import AsyncMock

    broker = NATSBroker(Config(agent_id="one", broker_url="nats://localhost:4222"))
    bad = Message(message_type="PING", receiver="two", **field)
    good = Message(message_type="PING", receiver="two")
    await broker.send(bad)
    await broker.send(good)
    broker.nc = AsyncMock(is_connected=True)
    await broker._drain_outbound()
    assert broker._outbound == []
    assert broker.get_statistics()["undeliverable"] == 1
    assert broker.get_statistics()["delivered"] == 1
    broker.nc.publish.assert_awaited_once()
