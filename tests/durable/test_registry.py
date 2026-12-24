"""Integration tests against the durable PostgreSQL authority."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry

pytestmark = pytest.mark.durable


@pytest.fixture
def registry(durable_db: Database) -> Registry:
    workspace = f"lab-{uuid4().hex}"
    durable_db.grant(durable_db.user, workspace, "worker", "echo@1")
    return Registry(durable_db, workspace)


def test_replacement_fences_stale_incarnation(registry: Registry) -> None:
    first = registry.register("worker", ["echo@1"])
    with pytest.raises(DurableError, match="AGENT_BUSY"):
        registry.register("worker", ["echo@1"])
    registry.renew("worker", first)
    registry.withdraw("worker", first)
    assert registry.discover("echo@1") == []
    second = registry.register("worker", ["echo@1"])
    assert first != second
    with pytest.raises(DurableError, match="STALE_AGENT"):
        registry.renew("worker", first)
    with pytest.raises(DurableError, match="STALE_AGENT"):
        registry.withdraw("worker", first)
    registry.renew("worker", second)
    assert registry.discover("echo@1") == [
        {"agent_id": "worker", "capabilities": ["echo@1"]}
    ]


def test_competing_registrations_have_one_owner(registry: Registry) -> None:
    start = Barrier(4, timeout=10)

    def attempt() -> str:
        start.wait()
        try:
            return registry.register("competitor", ["echo@1"])
        except DurableError as exc:
            assert exc.code == "AGENT_BUSY"
            return ""

    with ThreadPoolExecutor(max_workers=4) as pool:
        owners = [value for value in pool.map(lambda _: attempt(), range(4)) if value]
    assert len(owners) == 1
    registry.renew("competitor", owners[0])


def test_discovery_scoped_ordered_bounded(registry: Registry) -> None:
    for agent in ("z", "x", "y"):
        registry.register(agent, ["echo@1"])
    assert [a["agent_id"] for a in registry.discover("echo@1", 2)] == ["x", "y"]
    with pytest.raises(DurableError, match="FORBIDDEN"):
        registry.register("extra", ["echo@1", "echo@2"])
    with pytest.raises(DurableError, match="FORBIDDEN"):
        registry.discover("echo@2")
    other = Registry(registry.db, f"lab-{uuid4().hex}")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        other.discover("echo@1")
    assert len(registry.discover("echo@1")) == 3


@pytest.mark.parametrize(
    "agent, capabilities, ttl",
    [
        (" ", '["echo@1"]', "30"),
        ("e" * 129, '["echo@1"]', "30"),
        ("e", "[]", "30"),
        ("e", "[null]", "30"),
        ("e", '["echo@1", "echo@1"]', "30"),
        ("e", "null", "30"),
        ("e", "{", "30"),
        ("e", '["echo@1"]', "-1"),
        ("e", '["echo@1"]', "3601"),
    ],
)
def test_invalid_inputs_refused_by_authority(
    registry: Registry, agent: str, capabilities: str, ttl: str
) -> None:
    with pytest.raises(DurableError, match="INVALID"):
        registry.db.call("register_agent", registry.workspace, agent, capabilities, ttl)
    assert registry.discover("echo@1") == []


def test_invalid_bounds_do_not_change_registration(registry: Registry) -> None:
    incarnation = registry.register("worker", ["echo@1"], ttl=3600)
    with pytest.raises(DurableError, match="INVALID"):
        registry.renew("worker", incarnation, ttl=0)
    for limit in (0, 1001):
        with pytest.raises(DurableError, match="INVALID"):
            registry.discover("echo@1", limit)
    registry.withdraw("worker", incarnation)


def test_expired_owner_cannot_resurrect(registry: Registry) -> None:
    first = registry.register("expired", ["echo@1"])
    # Move expiry into the past instead of relying on wall-clock sleeps.
    with registry.db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.agents SET expires_at = clock_timestamp() "
            "WHERE workspace = %s AND agent_id = 'expired'",
            (registry.workspace,),
        )
    assert registry.discover("echo@1") == []
    with pytest.raises(DurableError, match="STALE_AGENT"):
        registry.renew("expired", first)
    assert registry.register("expired", ["echo@1"]) != first


def test_other_worker_cannot_impersonate_owner(registry: Registry) -> None:
    peer = Registry(replace(registry.db, user="maple_test_worker"), registry.workspace)
    registry.db.grant(peer.db.user, registry.workspace, "worker", "echo@1")
    registry.db.grant(registry.db.user, registry.workspace, "worker", "echo@2")
    token = registry.register("victim", ["echo@1", "echo@2"])
    assert peer.discover("echo@1") == [
        {"agent_id": "victim", "capabilities": ["echo@1"]}
    ]
    with pytest.raises(DurableError, match="STALE_AGENT"):
        peer.renew("victim", token)
    with pytest.raises(DurableError, match="STALE_AGENT"):
        peer.withdraw("victim", token)
    with pytest.raises(DurableError, match="AGENT_BUSY"):
        peer.register("victim", ["echo@1"])
    registry.renew("victim", token)
    assert registry.discover("echo@2")[0]["capabilities"] == ["echo@1", "echo@2"]
