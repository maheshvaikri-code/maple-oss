"""Shared route changes and fenced, one-shot failover with disposable hosts."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from typing import Any, Dict
from unittest.mock import Mock, call

import pytest

from maple.connect import (
    ConnectError,
    DistributedConnectorManager,
    Operation,
    SQLiteControlStore,
)
from maple.connect.regions import FailoverCoordinator, RegionalRouter


@pytest.fixture
def store(tmp_path: Path) -> SQLiteControlStore:
    authority = SQLiteControlStore(tmp_path / "authority")
    authority.initialize()
    return authority


def workers(
    store: SQLiteControlStore, tenant: str = "org"
) -> Dict[str, DistributedConnectorManager]:
    return {
        r: DistributedConnectorManager(tenant, store, audit=lambda *a: None)
        for r in ("east", "west")
    }


@pytest.mark.parametrize("order", ["east", ["east", "east"], ["missing"], [[1]], None])
def test_reject_invalid_order_without_writing(
    store: SQLiteControlStore, order: Any
) -> None:
    router = RegionalRouter("org", store, workers(store), Mock())
    with pytest.raises(ConnectError, match="invalid"):
        router.configure(order)
    assert router.report() == {"version": None, "order": []}


def test_tenant_and_writer_isolation(store: SQLiteControlStore, tmp_path: Path) -> None:
    for foreign in (
        workers(store, "other"),
        workers(SQLiteControlStore(tmp_path / "other")),
    ):
        with pytest.raises(ConnectError, match="invalid"):
            RegionalRouter("org", store, foreign, Mock())
    RegionalRouter("org", store, workers(store), Mock()).configure(["east"])
    assert store.rows("org") == []
    assert (
        RegionalRouter("other", store, workers(store, "other"), Mock()).report()[
            "order"
        ]
        == []
    )


def test_concurrent_drains_have_one_winner(store: SQLiteControlStore) -> None:
    router = RegionalRouter("org", store, workers(store), Mock())
    token = router.configure(["east", "west"])
    barrier = Barrier(2)

    def drain(region: str) -> str:
        peer = RegionalRouter("org", store, workers(store), Mock())
        barrier.wait(timeout=5)
        try:
            return peer.configure([region], expected=token)
        except ConnectError as exc:
            return exc.code

    with ThreadPoolExecutor(2) as pool:
        edits = list(pool.map(drain, ["east", "west"]))
    assert sorted(edits) == sorted(["conflict", router.report()["version"]])


@pytest.mark.parametrize("first", [False, TimeoutError("private")])
def test_select_healthy_worker_then_drain_all(
    store: SQLiteControlStore, first: Any
) -> None:
    nodes = workers(store)
    op = Operation("demo.read", "Read", (), lambda *_: "west", approval=False)
    nodes["west"].install(op, {"reader": {}}, deployment="demo", allow_custom=True)
    probe = Mock(side_effect=[first, True])
    router = RegionalRouter("org", store, nodes, probe)
    token = router.configure(("east", "west"))
    assert router.call("reader", op.name, {}) == "west"
    assert probe.call_args_list == [call("east"), call("west")]
    router.configure([], expected=token)
    with pytest.raises(ConnectError, match="unavailable"):
        router.call("reader", op.name, {})
    assert probe.call_count == 2


def test_no_replay_after_handler_failure(store: SQLiteControlStore) -> None:
    nodes = workers(store)
    effects = Mock(side_effect=RuntimeError("private"))
    op = Operation("demo.read", "Read", (), effects, approval=False)
    nodes["east"].install(op, {"reader": {}}, deployment="demo", allow_custom=True)
    nodes["west"].attach(op, deployment="demo", allow_custom=True)
    probe = Mock(return_value=True)
    router = RegionalRouter("org", store, nodes, probe)
    router.configure(["east", "west"])
    with pytest.raises(ConnectError, match="failed"):
        router.call("reader", op.name, {})
    effects.assert_called_once()
    probe.assert_called_once_with("east")


def test_drain_during_probe_prevents_dispatch(store: SQLiteControlStore) -> None:
    admin = RegionalRouter("org", store, workers(store), Mock())
    version = admin.configure(["east"])

    def probe(region: str) -> bool:
        admin.configure([], expected=version)
        return True

    router = RegionalRouter("org", store, workers(store), probe)
    with pytest.raises(ConnectError, match="conflict"):
        router.call("reader", "demo.read", {})


def test_corrupt_policy_fails_closed(store: SQLiteControlStore) -> None:
    probe = Mock()
    router = RegionalRouter("org", store, workers(store), probe)
    version = router.configure(["east"])
    with store._transaction() as cursor:
        cursor.execute("UPDATE maple_connect_controls SET document='{}'")
    with pytest.raises(ConnectError, match="control_unavailable"):
        router.call("reader", "demo.read", {})
    with pytest.raises(ConnectError, match="control_unavailable"):
        router.configure([], expected=version)
    probe.assert_not_called()


@pytest.fixture
def host() -> Dict[str, Mock]:
    return dict(
        fenced=Mock(return_value=True),
        identify=Mock(return_value="west"),
        replayed=Mock(return_value=True),
        documents=Mock(return_value=True),
        promote=Mock(return_value=True),
        is_primary=Mock(return_value=False),
    )


@pytest.mark.parametrize(
    "key,value",
    [
        ("fenced", 1),
        ("identify", "east"),
        ("replayed", False),
        ("documents", None),
        ("is_primary", True),
    ],
)
def test_refuse_missing_evidence(host: Dict[str, Mock], key: str, value: Any) -> None:
    host[key].return_value = value
    coordinator = FailoverCoordinator("west", **host)
    with pytest.raises(ConnectError, match="denied"):
        coordinator.run(authorized=True)
    host["promote"].assert_not_called()
    assert coordinator.state == "ready"


def test_uncertain_promotion_requires_reconciliation(host: Dict[str, Mock]) -> None:
    host["promote"].side_effect = TimeoutError("private")
    coordinator = FailoverCoordinator("west", **host)
    with pytest.raises(ConnectError, match="outcome_unknown") as caught:
        coordinator.run(authorized=True)
    assert caught.value.__context__ is None
    assert coordinator.state == "unknown"
    with pytest.raises(ConnectError, match="conflict"):
        coordinator.run(authorized=True)
    with pytest.raises(ConnectError, match="outcome_unknown"):
        coordinator.reconcile()
    host["is_primary"].return_value = True
    coordinator.reconcile()
    assert coordinator.state == "promoted"
    host["promote"].assert_called_once()


def test_exclusive_attempt_and_authorization(host: Dict[str, Mock]) -> None:
    started, release = Event(), Event()

    def promote() -> bool:
        started.set()
        assert release.wait(5)
        host["is_primary"].return_value = True
        return True

    host["promote"].side_effect = promote
    coordinator = FailoverCoordinator("west", **host)
    with pytest.raises(ConnectError, match="denied"):
        coordinator.run(authorized=False)
    host["fenced"].assert_not_called()
    with ThreadPoolExecutor(1) as pool:
        result = pool.submit(coordinator.run, authorized=True)
        try:
            assert started.wait(5)
            with pytest.raises(ConnectError, match="conflict"):
                coordinator.run(authorized=True)
            with pytest.raises(ConnectError, match="conflict"):
                coordinator.reconcile()
        finally:
            release.set()
        result.result(timeout=5)
    assert coordinator.state == "promoted"
    with pytest.raises(ConnectError, match="conflict"):
        coordinator.run(authorized=True)
    host["promote"].assert_called_once()


def test_authority_loss_before_dispatch(tmp_path: Path) -> None:
    path = tmp_path / "authority"
    store = SQLiteControlStore(path)
    store.initialize()

    def probe(region: str) -> bool:
        path.rename(tmp_path / "offline")
        return True

    router = RegionalRouter("org", store, workers(store), probe)
    router.configure(["west"])
    with pytest.raises(ConnectError, match="control_unavailable"):
        router.call("reader", "demo.read", {})


@pytest.mark.parametrize("health", [False, 1, "yes", None])
def test_no_healthy_region(store: SQLiteControlStore, health: Any) -> None:
    router = RegionalRouter("org", store, workers(store), Mock(return_value=health))
    router.configure(["east"])
    with pytest.raises(ConnectError, match="^unavailable$"):
        router.call("reader", "demo.read", {})


def test_ack_without_evidence_is_unknown(host: Dict[str, Mock]) -> None:
    coordinator = FailoverCoordinator("west", **host)
    with pytest.raises(ConnectError, match="outcome_unknown"):
        coordinator.run(authorized=True)
    host["is_primary"].return_value = True
    host["fenced"].side_effect = TimeoutError("private")
    with pytest.raises(ConnectError, match="outcome_unknown"):
        coordinator.reconcile()
    assert coordinator.state == "unknown"
    host["promote"].assert_called_once()


@pytest.mark.parametrize("region", ["admin.pause", "admin.resume"])
def test_reject_admin_action_as_region(store: SQLiteControlStore, region: str) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        RegionalRouter("org", store, {region: workers(store)["east"]}, Mock())
