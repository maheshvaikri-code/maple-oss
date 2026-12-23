# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy
# (Mahesh Vaikri)
#
# This file is part of MAPLE - Multi Agent Protocol Language Engine.
#
# MAPLE - Multi Agent Protocol Language Engine is free software: you can
# redistribute it and/or modify it under the terms of the GNU Affero General
# Public License as published by the Free Software Foundation, either version 3
# of the License, or (at your option) any later version.
# MAPLE - Multi Agent Protocol Language Engine is distributed in the hope that
# it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details. You should have received a copy of
# the GNU Affero General Public License along with MAPLE - Multi Agent Protocol
# Language Engine. If not, see <https://www.gnu.org/licenses/>.
"""Ground truth for the NATS transport, against a real server.

Every other transport in MAPLE is verified by running it. NATS was not: it
needs ``nats-py`` and a live server, neither of which exists on a developer
machine by default, so its behaviour was described rather than measured.

This module measures it. It runs in CI against a NATS service container and
**skips** anywhere a server is not reachable, so it never becomes a test that
quietly passes by not running.

Two kinds of test live here, and the second kind matters more:

1. What the transport **does** - delivery, statistics, unsubscribe.
2. What it **does not** - no backpressure, no undeliverable reporting, no
   remote routability. Those are asserted as *currently false* so that the day
   any of them changes, this file fails and the change is deliberate. They are
   the reason NATS is not in ``BROKER_FACTORIES`` (ADR-161), and they are the
   measurements the eventual implementation has to be designed against.
"""

import os
import subprocess
import sys
import time
import uuid

import pytest

from maple.agent.config import Config, PerformanceConfig
from maple.core.message import Message

pytestmark = pytest.mark.nats

DEFAULT_URL = "nats://127.0.0.1:4222"


def _server_url():
    return os.environ.get("MAPLE_NATS_URL", DEFAULT_URL)


@pytest.fixture(scope="module")
def nats_available():
    """Skip unless a real NATS server answers.

    Deliberately strict: an unreachable server is a skip, never a silent pass.
    """
    pytest.importorskip("nats", reason="nats-py is not installed")

    import asyncio

    from nats.aio.client import Client as NATS

    async def _probe():
        client = NATS()
        await client.connect(servers=[_server_url()], connect_timeout=5)
        await client.close()

    try:
        asyncio.run(asyncio.wait_for(_probe(), timeout=15))
    except Exception as exc:  # noqa: BLE001 - any failure means "no server"
        pytest.skip(f"no NATS server at {_server_url()}: {type(exc).__name__}")
    return _server_url()


def make_broker(nats_available, agent_id, **perf):
    from maple.broker.nats_broker import NATSBrokerSync

    config = Config(
        agent_id=agent_id,
        broker_url=nats_available,
        performance=PerformanceConfig(**perf) if perf else None,
    )
    return NATSBrokerSync(config)


def _wait_until(predicate, seconds):
    """Poll until true or the deadline passes. Returns whether it became true."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


@pytest.fixture
def subject():
    """A unique agent id, so tests cannot see each other's traffic."""
    return f"probe-{uuid.uuid4().hex[:10]}"


class TestWeCallTheDriverCorrectly:
    """The first live run found that MAPLE could not connect to NATS at all.

    ``connect()`` passed ``max_payload``, which nats-py's ``Client.connect``
    does not accept - in NATS that value is advertised by the *server*. Every
    connection attempt raised TypeError, so this transport had never worked,
    and nothing caught it because the code was inspected rather than executed.

    This test needs the driver but not a server, so it catches the whole class
    of "we call the library wrongly" cheaply.
    """

    def test_every_connect_kwarg_exists_in_the_driver(self):
        import inspect
        import re

        pytest.importorskip("nats")
        from nats.aio.client import Client

        from maple.broker import nats_broker

        source = inspect.getsource(nats_broker.NATSBroker.connect)
        call = source.split("self.nc.connect(", 1)[1].split(")", 1)[0]
        passed = set(re.findall(r"(\w+)\s*=", call))

        accepted = set(inspect.signature(Client.connect).parameters)
        unknown = passed - accepted

        assert not unknown, (
            f"connect() passes {sorted(unknown)}, which nats-py does not "
            "accept - every connection would raise TypeError"
        )

    def test_max_payload_is_not_passed_to_connect(self):
        """Pinned specifically, because it is the one that was wrong and it
        reads plausibly enough to be added back."""
        import inspect

        from maple.broker import nats_broker

        source = inspect.getsource(nats_broker.NATSBroker.connect)
        call = source.split("self.nc.connect(", 1)[1].split(")", 1)[0]
        assert "max_payload" not in call, (
            "max_payload is advertised by the NATS server, not set by the "
            "client; passing it makes every connection fail"
        )


class TestConfigurationReachesTheClient:
    """`broker_url` was ignored entirely.

    `NATSConfig.servers` defaulted to localhost:4222 and nothing read
    `config.broker_url`, so `Agent(Config(broker_url="nats://prod:4222"))`
    connected to localhost and looked healthy. Found because a test that
    pointed at a dead port reported success - it had never been pointing
    there. Same defect class as ADR-157, in a transport nobody could execute.

    Needs no server: it is about what the client is told.
    """

    def _broker(self, url, nats_config=None):
        pytest.importorskip("nats")
        from maple.broker.nats_broker import NATSBroker

        return NATSBroker(
            Config(agent_id="probe", broker_url=url), nats_config=nats_config
        )

    def test_the_configured_url_is_what_gets_used(self):
        broker = self._broker("nats://prod-cluster:4222")
        assert broker.nats_config.servers == [
            "nats://prod-cluster:4222"
        ], "broker_url did not reach the client; it would connect elsewhere"

    def test_a_non_nats_url_falls_back_to_the_default(self):
        broker = self._broker("memory://x")
        assert broker.nats_config.servers == ["nats://localhost:4222"]

    def test_an_explicit_nats_config_still_wins(self):
        pytest.importorskip("nats")
        from maple.broker.nats_broker import NATSConfig

        explicit = NATSConfig(servers=["nats://explicit:4222"])
        broker = self._broker("nats://ignored:4222", nats_config=explicit)
        assert broker.nats_config.servers == [
            "nats://explicit:4222"
        ], "a caller who built a NATSConfig knows more than the URL does"


class TestTheSyncWrapperKeepsItsLoopRunning:
    """`run_until_complete` drives the loop only during one call.

    A subscription registered by `subscribe()` therefore had nothing
    dispatching its callbacks afterwards, and **no message was ever
    delivered** - measured against a live server: the publish succeeded and
    the subscriber never heard it. The wrapper now owns a loop thread.
    """

    def test_the_loop_runs_between_calls(self, nats_available):
        broker = make_broker(nats_available, "loopcheck")
        try:
            assert broker.loop.is_running(), (
                "the event loop is not running between calls, so nothing can "
                "dispatch subscription callbacks"
            )
            assert broker._loop_thread.is_alive()
        finally:
            broker.disconnect()

    def test_disconnect_stops_the_loop_thread(self, nats_available):
        broker = make_broker(nats_available, "loopstop")
        broker.connect()
        thread = broker._loop_thread
        broker.disconnect()
        thread.join(timeout=10)
        assert not thread.is_alive(), "the loop thread outlived disconnect()"


class TestWhatTheTransportDoes:
    def test_preconnect_messages_drain_in_order(self, nats_available, subject):
        broker = make_broker(nats_available, "queue-test", max_queue_size=2)
        received = []
        try:
            assert broker.subscribe(subject, received.append).is_ok()
            messages = [
                Message(message_type="PING", receiver=subject, payload={"n": i})
                for i in range(2)
            ]
            for message in messages:
                assert broker.send(message) == str(message.message_id)
            assert broker.get_statistics()["delivered"] == 0
            assert broker.connect().is_ok()
            assert _wait_until(lambda: len(received) == 2, 5)
            assert [m.to_dict() for m in received] == [m.to_dict() for m in messages]
            assert broker.get_statistics()["delivered"] == 2
        finally:
            broker.disconnect()

    def test_a_message_crosses_the_broker(self, nats_available, subject):
        received = []
        consumer = make_broker(nats_available, "consumer")
        assert consumer.connect().is_ok()
        producer = make_broker(nats_available, "producer")
        assert producer.connect().is_ok()
        try:
            assert consumer.subscribe(subject, received.append).is_ok()
            time.sleep(0.5)  # let the subscription register server-side

            message_id = producer.send(
                Message(message_type="PING", receiver=subject, payload={"n": 1})
            )
            assert (
                isinstance(message_id, str) and message_id
            ), "send() must return a message id (ADR-170)"

            deadline = time.time() + 15
            while not received and time.time() < deadline:
                time.sleep(0.05)

            assert received, "a message published to NATS never arrived"
            assert received[0].payload["n"] == 1
        finally:
            consumer.disconnect()
            producer.disconnect()

    def test_statistics_count_what_was_published(self, nats_available, subject):
        """Counts sends that were actually published.

        A receiver nobody serves is dead-lettered rather than published now
        (ADR-168), so this subscribes first - otherwise it would be measuring
        the undeliverable path and calling it delivery.
        """
        consumer = make_broker(nats_available, "consumer")
        assert consumer.connect().is_ok()
        producer = make_broker(nats_available, "producer")
        assert producer.connect().is_ok()
        try:
            consumer.subscribe(subject, lambda m: None)
            _wait_until(lambda: producer.is_routable(subject), 15)

            before = producer.get_statistics()["delivered"]
            for i in range(5):
                producer.send(
                    Message(message_type="X", receiver=subject, payload={"i": i})
                )
            after = producer.get_statistics()["delivered"]

            assert after - before == 5, (
                "delivered counts what this client handed to NATS; it moved by "
                f"{after - before} for 5 sends"
            )
            assert producer.get_statistics()["undeliverable"] == 0
        finally:
            consumer.disconnect()
            producer.disconnect()

    def test_unsubscribe_stops_delivery(self, nats_available, subject):
        received = []
        consumer = make_broker(nats_available, "consumer")
        assert consumer.connect().is_ok()
        producer = make_broker(nats_available, "producer")
        assert producer.connect().is_ok()
        try:
            consumer.subscribe(subject, received.append)
            time.sleep(0.5)
            consumer.unsubscribe(subject)
            time.sleep(0.5)

            producer.send(Message(message_type="X", receiver=subject, payload={"n": 2}))
            time.sleep(2.0)

            assert received == [], "delivery continued after unsubscribe"
        finally:
            consumer.disconnect()
            producer.disconnect()

    def test_connect_reports_failure_for_an_unreachable_server(self):
        """A refused connection must be a typed error, not an exception."""
        pytest.importorskip("nats")
        from maple.broker.nats_broker import NATSBrokerSync

        broker = NATSBrokerSync(
            Config(agent_id="nowhere", broker_url="nats://127.0.0.1:4"),
        )
        # Before broker_url was honoured this quietly connected to
        # localhost:4222 and passed for the wrong reason.
        assert broker.broker.nats_config.servers == ["nats://127.0.0.1:4"]
        try:
            result = broker.connect()
            assert result.is_err(), "connecting to a dead port reported success"
        finally:
            broker._stop_loop()


class TestWhatTheTransportDoesNotDo:
    """Asserted as currently false, so the day it changes is deliberate.

    These are the measurements the conformance work has to be designed
    against - not opinions about NATS, but what this client actually does.
    """

    def test_backpressure_refuses_once_the_outbound_queue_is_full(
        self, nats_available, subject
    ):
        """Was asserted impossible; a bounded outbound queue made it real
        (ADR-170). The bound is MAPLE's own - core NATS publish has nothing to
        be full - and it means this client is producing faster than it can
        hand off."""
        from maple.error.types import BrokerOverflowError

        # not connected, so nothing drains and the queue actually fills
        producer = make_broker(nats_available, "producer", max_queue_size=3)
        try:
            for i in range(3):
                assert isinstance(
                    producer.send(
                        Message(message_type="X", receiver=subject, payload={"i": i})
                    ),
                    str,
                ), "send() must return a message id, not a Result (ADR-170)"

            with pytest.raises(BrokerOverflowError) as excinfo:
                producer.send(Message(message_type="X", receiver=subject, payload={}))
            assert excinfo.value.error["errorType"] == "QUEUE_FULL"
            assert producer.get_statistics()["refused"] >= 1
        finally:
            producer._stop_loop()

    def test_an_oversized_payload_is_refused_at_the_edge(self, nats_available, subject):
        """Also flipped by ADR-170: a bounded count is no protection if one
        message can be arbitrarily large."""
        from maple.error.types import BrokerOverflowError

        producer = make_broker(nats_available, "producer", max_message_bytes=512)
        assert producer.connect().is_ok()
        try:
            with pytest.raises(BrokerOverflowError) as excinfo:
                producer.send(
                    Message(
                        message_type="BIG",
                        receiver=subject,
                        payload={"blob": "z" * 4000},
                    )
                )
            assert excinfo.value.error["errorType"] == "MESSAGE_TOO_LARGE"
        finally:
            producer.disconnect()

    def test_undeliverable_is_reported_now(self, nats_available, subject):
        """Was asserted absent; presence made it real (ADR-168).

        A receiver nobody serves is counted and dead-lettered rather than
        published into a subject with no listener.
        """
        dead = []
        producer = make_broker(nats_available, "producer")
        producer.set_undeliverable_handler(
            lambda receiver, message: dead.append(receiver)
        )
        assert producer.connect().is_ok()
        try:
            before = producer.get_statistics()["undeliverable"]
            producer.send(Message(message_type="X", receiver=subject, payload={}))

            assert producer.get_statistics()["undeliverable"] == before + 1
            assert dead == [subject], "the dead-letter hook did not fire"
        finally:
            producer.disconnect()

    def test_routability_sees_a_remote_subscriber_now(self, nats_available, subject):
        """Was asserted impossible; presence made it real (ADR-168).

        One broker subscribes and a *different* broker can tell - which is
        what makes Agent.send(require_routable=True) meaningful over NATS.
        """
        consumer = make_broker(nats_available, "consumer")
        assert consumer.connect().is_ok()
        producer = make_broker(nats_available, "producer")
        assert producer.connect().is_ok()
        try:
            assert producer.is_routable(subject) is False

            consumer.subscribe(subject, lambda m: None)
            assert _wait_until(
                lambda: producer.is_routable(subject), 15
            ), "a subscription made on another broker never became visible"
        finally:
            consumer.disconnect()
            producer.disconnect()

    def test_an_agent_we_serve_ourselves_needs_no_beacon(self, nats_available, subject):
        """No liveness window for the local case."""
        broker = make_broker(nats_available, "solo")
        assert broker.connect().is_ok()
        try:
            broker.subscribe(subject, lambda m: None)
            assert broker.is_routable(subject) is True
        finally:
            broker.disconnect()

    def test_a_separation_policy_is_refused(self, nats_available):
        """ADR-157: a control that cannot run must refuse."""
        from maple.error.types import SecurityError

        broker = make_broker(nats_available, "producer")
        with pytest.raises(SecurityError):
            broker.set_separation_policy(object())


class TestTheCapabilityDeclarationMatchesReality:
    """The flags are a promise. This checks the promise against the server."""

    def test_flags_still_say_what_the_tests_above_measured(self):
        pytest.importorskip("nats")
        from maple.broker.nats_broker import NATSBrokerSync

        caps = NATSBrokerSync.CAPABILITIES
        # Real now, built on presence (ADR-168).
        assert caps.reports_undeliverable is True
        assert caps.supports_routability_check is True
        # Still absent: core NATS publish holds no queue to be full, and the
        # contract wants a raise where this transport returns a Result.
        assert caps.applies_backpressure is True  # outbound queue, ADR-170
        assert caps.enforces_security_policy is False
        assert caps.cross_process is True


def test_distributed_agents_exchange_reply_across_processes(
    nats_available: str, subject: str
) -> None:
    """Launch both peers without a startup delay to exercise discovery."""
    command = [
        sys.executable,
        "-m",
        "examples.distributed_agents",
        "--worker-id",
        subject,
    ]
    env = {**os.environ, "MAPLE_NATS_URL": nats_available}
    with subprocess.Popen(
        [*command, "worker"], stdin=subprocess.PIPE, text=True, env=env
    ) as worker:
        try:
            caller = subprocess.run(
                [*command, "requester"],
                capture_output=True,
                text=True,
                env=env,
                timeout=25,
            )
            assert caller.returncode == 0, caller.stderr
            assert f"{subject} replied: Hello, MAPLE!" in caller.stdout.splitlines()
            worker.communicate(input="\n", timeout=10)
            assert worker.returncode == 0
        finally:
            if worker.poll() is None:
                worker.kill()


def test_worker_joins_after_callers_initial_beacon(nats_available, subject):
    """The worker must wait for a return route without repeating the request."""
    from maple.agent.agent import Agent

    caller = Agent(Config(agent_id=f"caller-{subject}", broker_url=nats_available))
    worker = Agent(Config(agent_id=subject, broker_url=nats_available))
    calls = []

    @worker.handler("PING")
    def ping(message):
        calls.append(message.message_id)
        return Message("PONG", payload=message.payload)

    try:
        caller.start()
        caller.broker._await(caller.broker.broker.nc.flush())
        worker.start()
        request = Message("PING", receiver=subject, payload={"sequence": 1})
        result = caller.request(request, timeout="5s")
        assert result.is_ok(), result
        assert result.unwrap().payload == request.payload
        assert calls == [request.message_id]
    finally:
        worker.stop()
        caller.stop()
