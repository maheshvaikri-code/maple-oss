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
