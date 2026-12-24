"""Regular Agents with independent PostgreSQL logins and real mTLS sessions."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from queue import Queue
from typing import Iterator, cast
from uuid import uuid4

import pytest

from maple.agent.agent import Agent
from maple.agent.config import Config
from maple.broker._secure_agent import SecureAgentBroker
from maple.broker.broker import MessageBroker
from maple.core.message import Message
from maple.durable.db import Database
from maple.durable.registry import Registry
from tests.broker import test_secure_nats as transport
from tests.durable import conftest as postgres

pytestmark = [pytest.mark.durable, pytest.mark.nats]
durable_db = postgres.durable_db
secure_url = transport.secure_url
_CAP = "echo@1"


@pytest.fixture
def workspace(durable_db: Database) -> str:
    ws = f"route-{uuid4().hex}"
    for name in ("alpha", "beta"):
        with durable_db._transaction() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (name,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE ROLE "{name}" LOGIN')
        durable_db.grant(name, ws, "worker", _CAP)
    return ws


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
@pytest.mark.asyncio
async def test_agents_check_live_grants_at_both_boundaries(
    durable_db: Database,
    workspace: str,
    secure_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(Agent, "_shared_registry", None)

    @contextmanager
    def running(
        name: str,
    ) -> Iterator[tuple[Agent, SecureAgentBroker, Queue[Message]]]:
        registry = Registry(replace(durable_db, user=name), workspace)
        channel = transport.peer(name, tmp_path, secure_url)
        broker = SecureAgentBroker(channel, registry, _CAP)
        config = Config(name, secure_url.replace("tls://", "nats://"), [_CAP])
        # Agent still annotates injected transports as the concrete memory broker.
        agent = Agent(config, broker=cast(MessageBroker, broker))
        inbox: Queue[Message] = Queue()
        agent.register_handler("PING", inbox.put)
        agent.start()
        try:
            assert Agent._shared_registry is None
            yield agent, broker, inbox
        finally:
            assert agent.stop() == 0

    work = Message("PING", receiver="beta").with_link("work")
    reply = Message("PING", receiver="alpha").with_link("reply")
    with running("alpha") as (alpha, a, alpha_inbox):
        assert a.discover() == ()
        assert alpha.send(work).is_err()
        with running("beta") as (beta, b, beta_inbox):
            assert a.discover() == ("beta",)
            assert b.discover() == ("alpha",)
            assert alpha.send(work.with_link("reply")).is_err()
            assert alpha.send(work, require_routable=True).is_ok()
            assert beta_inbox.get(timeout=5).to_dict() == work.to_dict()
            assert beta.send(reply, require_routable=True).is_ok()
            assert alpha_inbox.get(timeout=5).to_dict() == reply.to_dict()

            with durable_db._transaction() as cur:
                cur.execute(
                    "UPDATE maple_v1.grants SET capability='other' "
                    "WHERE workspace=%s AND principal='beta' AND capability=%s",
                    (workspace, _CAP),
                )
            assert a.discover() == b.discover() == ()
            assert alpha.send(work).is_err()
            assert beta.send(reply).is_err()

            # A valid certificate alone still permits direct NATS publish.
            # Wait for the receiver's decision before restoring the grant.
            assert a.get_statistics()["refused"] == 0
            async with transport.peer("beta", tmp_path, secure_url) as sender:
                await sender.send(reply)

            async def wait_for_refusal() -> None:
                while not a.get_statistics()["refused"]:
                    await asyncio.sleep(0.01)

            await asyncio.wait_for(wait_for_refusal(), timeout=5)
            assert alpha.messages_received == beta.messages_received == 1
            durable_db.grant("beta", workspace, "worker", _CAP)
            assert a.discover() == ("beta",)
            fresh = Message("PING", receiver="alpha").with_link("reply")
            assert beta.send(fresh).is_ok()
            assert alpha_inbox.get(timeout=5).to_dict() == fresh.to_dict()
            assert a.get_statistics()["refused"] == 1
        assert a.discover() == ()
        assert alpha.send(work).is_err()

    observer = Registry(replace(durable_db, user="alpha"), workspace)
    assert observer.discover(_CAP) == []
    assert Agent._shared_registry is None
