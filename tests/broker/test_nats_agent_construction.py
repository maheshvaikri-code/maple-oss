"""NATS selection through Agent, without connecting to a server."""

import threading
from unittest.mock import AsyncMock, Mock
from urllib.parse import urlparse

import pytest

from maple.agent.agent import Agent
from maple.agent.config import Config, SecurityConfig
from maple.broker import nats_broker
from maple.error.types import BrokerUnavailableError


def _protected_config():
    return Config(
        agent_id="sender",
        broker_url="nats://CaseSensitiveUser@example.invalid:4223",
        security=SecurityConfig("jwt", {}, require_links=True),
    )


def test_refusal_starts_no_loop(monkeypatch):
    monkeypatch.setattr(nats_broker, "NATS_AVAILABLE", True)
    before = set(threading.enumerate())
    with pytest.raises(BrokerUnavailableError) as caught:
        Agent(_protected_config())

    assert caught.value.error["errorType"] == "BROKER_CANNOT_ENFORCE_SECURITY"
    assert "CaseSensitiveUser" not in str(caught.value)
    assert caught.value.error["details"] == {
        "broker": "NATSBrokerSync",
        "unenforcedControls": ["require_links"],
    }
    assert not [
        thread
        for thread in set(threading.enumerate()) - before
        if thread.name == "maple-nats-loop"
    ]


def test_missing_driver_precedes_policy(monkeypatch):
    monkeypatch.setattr(nats_broker, "NATS_AVAILABLE", False)
    with pytest.raises(BrokerUnavailableError) as caught:
        Agent(_protected_config())
    assert caught.value.error["errorType"] == "BROKER_DEPENDENCY_MISSING"
    assert "CaseSensitiveUser" not in str(caught.value)


@pytest.mark.parametrize("scheme", ["nats", "NATS", "NaTs"])
def test_configured_server(monkeypatch, scheme, caplog):
    caplog.set_level("INFO")
    monkeypatch.setattr(nats_broker, "NATS_AVAILABLE", True)
    url = f"{scheme}://CaseSensitiveUser@example.invalid:4223"
    agent = Agent(Config(agent_id="sender", broker_url=url))
    try:
        assert agent.broker.broker.nats_config.servers == [url]
        assert "CaseSensitiveUser" not in caplog.text
        registry = Mock()
        monkeypatch.setattr(Agent, "_shared_registry", registry)
        agent._auto_register()
        metadata = registry.register_agent.call_args.kwargs["metadata"]
        assert metadata["broker_url"] == f"{scheme}://example.invalid:4223"
    finally:
        agent.broker.disconnect()


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_connection_logs_omit_credentials(monkeypatch, caplog, fail):
    caplog.set_level("INFO")
    url = "NaTs://CaseSensitiveUser@example.invalid:4223"
    client = AsyncMock()
    client.connected_url = urlparse(url)
    if fail:
        client.connect.side_effect = OSError(url)
    monkeypatch.setattr(nats_broker, "NATS_AVAILABLE", True)
    monkeypatch.setattr(nats_broker, "NATS", lambda: client)
    broker = nats_broker.NATSBroker(Config(agent_id="sender", broker_url=url))
    monkeypatch.setattr(broker, "_start_presence", AsyncMock())
    client.max_payload = 1024 * 1024
    result = await broker.connect()
    assert result.is_err() == fail
    if fail:
        assert "CaseSensitiveUser" not in str(result.unwrap_err())
    else:
        assert "CaseSensitiveUser" not in str(await broker.get_cluster_info())
    await broker._error_callback(OSError(url))
    assert "CaseSensitiveUser" not in caplog.text
