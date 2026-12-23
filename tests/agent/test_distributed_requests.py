"""Agent request routing over a broker with one persistent subscription."""

import queue
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from maple.agent.agent import Agent
from maple.agent.config import Config
from maple.core.message import Message
from maple.core.result import Result
from maple.error.types import BrokerUnavailableError


class Transport:
    def __init__(self):
        self.sent = queue.Queue()
        self.closed = False
        self.online = True

    def connect(self):
        return Result.ok(None)

    def subscribe(self, agent_id, handler):
        self.deliver = handler
        return Result.ok(None)

    def is_routable(self, receiver):
        return self.online

    def send(self, message):
        self.sent.put(message)
        return message.message_id

    def disconnect(self):
        self.closed = True


def caller():
    return Agent(Config(agent_id="client", broker_url="nats://localhost"), Transport())


def request(key):
    return Message(
        message_type="PING", receiver="worker", metadata={"correlationId": key}
    )


def reply(key, sender="worker"):
    return Message(
        message_type="PONG",
        sender=sender,
        receiver="client",
        metadata={"correlationId": key},
        payload={"key": key},
    )


@pytest.mark.parametrize("stage", ["connect", "subscribe"])
def test_start_failure_closes_transport(stage):
    agent = caller()
    error = {"errorType": "NATS_ERROR", "message": "offline"}
    setattr(agent.broker, stage, lambda *args: Result.err(error))
    with pytest.raises(BrokerUnavailableError) as caught:
        agent.start()
    assert caught.value.error == error
    assert agent.broker.closed
    assert not agent.running
    assert agent.handler_thread is None


def test_out_of_order_replies_and_unrelated_messages():
    agent = caller()
    unrelated = threading.Event()
    agent.register_handler("PONG", lambda message: unrelated.set())
    agent.start()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            calls = [
                pool.submit(agent.request, request(key), "3s") for key in ("a", "b")
            ]
            for _ in calls:
                agent.broker.sent.get(timeout=1)
            duplicate = agent.request(request("a"), "1s")
            assert duplicate.unwrap_err()["errorType"] == "DUPLICATE_CORRELATION_ID"
            agent.broker.deliver(reply("a", "other"))
            assert unrelated.wait(1)
            assert not calls[0].done()
            for key in ("b", "a"):
                agent.broker.deliver(reply(key))
            assert [call.result().unwrap().payload["key"] for call in calls] == [
                "a",
                "b",
            ]
        assert not agent._pending_requests
    finally:
        agent.stop()


def test_timeout_and_send_error_release_waiter():
    agent = caller()
    agent.start()
    try:
        agent.broker.online = False
        assert (
            agent.request(request("a"), "10ms").unwrap_err()["errorType"] == "TIMEOUT"
        )
        assert agent.broker.sent.empty()
        agent.broker.online = True
        assert (
            agent.request(request("a"), "10ms").unwrap_err()["errorType"] == "TIMEOUT"
        )
        assert agent.broker.sent.qsize() == 1

        def fail_send(message):
            raise OSError("offline")

        agent.broker.send = fail_send
        assert (
            agent.request(request("a"), "1s").unwrap_err()["errorType"] == "SEND_ERROR"
        )
        assert not agent._pending_requests
    finally:
        agent.stop()


def test_shutdown_wakes_waiter():
    agent = caller()
    agent.start()
    with ThreadPoolExecutor(max_workers=1) as pool:
        call = pool.submit(agent.request, request("a"), "5s")
        try:
            agent.broker.sent.get(timeout=1)
        finally:
            agent.stop()
        assert call.result(timeout=1).unwrap_err()["errorType"] == "AGENT_STOPPED"
        assert not agent._pending_requests


@pytest.mark.parametrize("key", ["", None, ["not-a-string"]])
def test_invalid_correlation_never_sends(key):
    agent = caller()
    agent.start()
    try:
        assert (
            agent.request(request(key)).unwrap_err()["errorType"] == "INVALID_REQUEST"
        )
        assert agent.broker.sent.empty()
    finally:
        agent.stop()


@pytest.mark.parametrize("stage", ["connect", "subscribe"])
def test_nats_start_failure_releases_loop(monkeypatch, stage):
    from unittest.mock import AsyncMock

    from maple.broker import nats_broker

    monkeypatch.setattr(nats_broker, "NATS_AVAILABLE", True)
    agent = Agent(Config(agent_id="client", broker_url="nats://localhost"))
    transport = agent.broker.broker
    error = {"errorType": "NATS_ERROR", "message": "offline"}
    transport.connect = AsyncMock(return_value=Result.ok(None))
    setattr(transport, stage, AsyncMock(return_value=Result.err(error)))
    with pytest.raises(BrokerUnavailableError):
        agent.start()
    assert not agent.broker._loop_thread.is_alive()
    assert not agent.running


@pytest.mark.asyncio
async def test_only_unexpected_disconnect_warns(monkeypatch, caplog):
    from maple.broker import nats_broker

    monkeypatch.setattr(nats_broker, "NATS_AVAILABLE", True)
    broker = nats_broker.NATSBroker(
        Config(agent_id="client", broker_url="nats://localhost")
    )
    broker.running = True
    await broker._disconnected_callback()
    assert "reconnect" in caplog.text
    caplog.clear()
    await broker.disconnect()
    await broker._disconnected_callback()
    assert "reconnect" not in caplog.text
