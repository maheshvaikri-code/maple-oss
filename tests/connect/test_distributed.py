"""Policy and admission boundaries across independent worker instances."""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import pytest

from maple.connect import (
    ConnectError,
    DistributedConnectorManager,
    Limits,
    SQLiteControlStore,
    business_reader,
    render_dashboard,
    telegram,
)

NAME = "stripe.read"
ARGS = {"resource": "item"}
ACCESS = {"reader": {"resource": ["item"]}}
DEPLOY = "build-1"


@pytest.fixture
def store(tmp_path: Path) -> SQLiteControlStore:
    authority = SQLiteControlStore(tmp_path / "controls")
    authority.initialize()
    return authority


def worker(
    store: SQLiteControlStore, tenant: str = "org", **kwargs: Any
) -> DistributedConnectorManager:
    return DistributedConnectorManager(
        tenant,
        store,
        audit=kwargs.pop("audit", lambda *a: None),
        approve=kwargs.pop("approve", lambda *a: True),
        resolve=kwargs.pop("resolve", lambda *a: "fixture-private"),
        **kwargs,
    )


def operation(handler: Any) -> Any:
    return replace(business_reader("stripe", {"item": ("prod_1",)}), handler=handler)


def test_restart_and_reinstall(store: SQLiteControlStore) -> None:
    op = operation(Mock(return_value={"active": True}))
    admin = worker(store)
    first = admin.install(op, ACCESS, deployment=DEPLOY)
    with pytest.raises(ConnectError, match="conflict"):
        admin.install(op, ACCESS, deployment=DEPLOY)
    peer = worker(store)
    assert peer.search("reader") == []
    assert peer.report()["operations"][0]["attached"] is False
    with pytest.raises(ConnectError, match="conflict"):
        peer.attach(op, deployment="wrong")
    with pytest.raises(ConnectError, match="conflict"):
        peer.attach(replace(op, credential="different"), deployment=DEPLOY)
    assert peer.attach(op, deployment=DEPLOY) == first
    assert peer.search("reader")[0].credential is None
    reg = peer.registry("reader")
    assert reg.execute(NAME, ARGS).unwrap() == {"active": True}
    admin.remove(NAME, expected=first)
    second = admin.install(op, ACCESS, deployment=DEPLOY)
    assert first != second and not peer.search("reader")
    peer.attach(op, deployment=DEPLOY)
    assert reg.execute(NAME, ARGS).is_err()
    with pytest.raises(ConnectError, match="conflict"):
        admin.remove(NAME, expected=first)
    assert peer.call("reader", NAME, ARGS) == {"active": True}
    assert op.handler.call_count == 2
    assert not worker(store, "other").report()["operations"]


def test_concurrent_writers(store: SQLiteControlStore) -> None:
    admin = worker(store)
    op = operation(Mock())
    version = admin.install(op, ACCESS, deployment=DEPLOY)
    reg = admin.registry("reader")

    def write(i: int) -> str:
        try:
            return worker(store).set_enabled(NAME, False, expected=version)
        except ConnectError as exc:
            return exc.code

    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(write, range(6)))
    assert results.count("conflict") == 5
    admin.set_enabled(NAME, True, expected=admin.report()["operations"][0]["version"])
    assert reg.execute(NAME, ARGS).is_err()
    op.handler.assert_not_called()


@pytest.mark.parametrize("stage", ["approve", "resolve"])
def test_revoke_mid_call(store: SQLiteControlStore, stage: str) -> None:
    admin = worker(store)
    op = operation(Mock())
    version = admin.install(op, ACCESS, deployment=DEPLOY)

    def revoke(*args: Any) -> Any:
        admin.set_access(NAME, {}, expected=version)
        return True if stage == "approve" else "fixture"

    audit = Mock(return_value=None)
    observe = Mock()
    callbacks: Any = {stage: revoke}
    peer = worker(store, audit=audit, observe=observe, **callbacks)
    peer.attach(op, deployment=DEPLOY)
    with pytest.raises(ConnectError, match="denied"):
        peer.call("reader", NAME, ARGS)
    assert [e.args[3] for e in audit.call_args_list] == ["start", "denied"]
    assert observe.call_args.args[3] == "denied"
    assert peer.search("reader") == []
    op.handler.assert_not_called()
    assert admin.report()["operations"][0]["health"]["in_flight"] == 0


def test_capacity_and_revocation_during_execution(store: SQLiteControlStore) -> None:
    admin = worker(store)
    peer = worker(store)

    def handler(*args: Any) -> int:
        with pytest.raises(ConnectError, match="busy"):
            admin.remove(NAME, expected=version)
        with pytest.raises(ConnectError, match="busy"):
            peer.call("reader", NAME, ARGS)
        admin.set_enabled(NAME, False, expected=version)
        return 1

    op = operation(handler)
    version = admin.install(
        op, ACCESS, deployment=DEPLOY, limits=Limits(concurrency=1, calls=2)
    )
    peer.attach(op, deployment=DEPLOY)
    assert admin.call("reader", NAME, ARGS) == 1
    health = peer.report()["operations"][0]["health"]
    assert (health["busy"], health["in_flight"], health["successes"]) == (1, 0, 1)


def test_shared_quota_and_privacy(store: SQLiteControlStore) -> None:
    admin = worker(store)
    op = operation(Mock(return_value={"result": "private-output"}))
    version = admin.install(op, ACCESS, deployment=DEPLOY, limits=Limits(calls=1))
    peer = worker(store)
    peer.attach(op, deployment=DEPLOY)
    with pytest.raises(ConnectError, match="denied"):
        peer.call("reader", NAME, {"resource": "unlisted"})
    peer.call("reader", NAME, ARGS)
    admin.set_access(NAME, ACCESS, expected=version)
    with pytest.raises(ConnectError, match="rate_limited"):
        admin.call("reader", NAME, ARGS)
    report = peer.report()
    assert report["operations"][0]["health"]["rate_limited"] == 1
    html = render_dashboard(report)
    assert NAME in html
    for value in ("reader", DEPLOY, report["operations"][0]["version"]):
        assert value not in html
    for value in ("fixture-private", "private-output", "unlisted"):
        assert value not in json.dumps(store.rows("org")) + html


def test_shared_circuit(store: SQLiteControlStore) -> None:
    admin = worker(store)
    op = operation(Mock(side_effect=ValueError))
    admin.install(op, ACCESS, deployment=DEPLOY, limits=Limits(failures=1))
    peer = worker(store)
    peer.attach(op, deployment=DEPLOY)
    with pytest.raises(ConnectError, match="failed"):
        peer.call("reader", NAME, ARGS)
    with pytest.raises(ConnectError, match="circuit_open"):
        admin.call("reader", NAME, ARGS)
    op.handler.assert_called_once()


@pytest.mark.parametrize("stage", ["resolve", "handler"])
def test_lease_deadline(store: SQLiteControlStore, stage: str) -> None:
    now = [1.0]

    def advance(*args: Any) -> str:
        now[0] += 1
        return "fixture"

    handler = Mock(side_effect=advance)
    admin = worker(store, resolve=advance if stage == "resolve" else lambda *a: "other")
    admin.install(operation(handler), ACCESS, deployment=DEPLOY, lease=1)
    with patch.object(store, "_now", side_effect=lambda cur: now[0]):
        with pytest.raises(ConnectError, match="failed"):
            admin.call("reader", NAME, ARGS)
        health = admin.report()["operations"][0]["health"]
        assert health["expired"] == health["failures"] == 1
        assert handler.call_count == int(stage == "handler")


def test_outage(store: SQLiteControlStore) -> None:
    resolve = Mock()
    op = operation(Mock())
    admin = worker(store, resolve=resolve)
    admin.install(op, ACCESS, deployment=DEPLOY)
    reg = admin.registry("reader")
    with patch.object(store, "_connect", side_effect=RuntimeError("private")):
        with pytest.raises(ConnectError, match="control_unavailable"):
            admin.call("reader", NAME, ARGS)
        assert reg.execute(NAME, ARGS).is_err()
    resolve.assert_not_called()
    op.handler.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        {"schema": True},
        {"enabled": 1},
        {"limits": {}},
        {"fields": "oops"},
        {"policy": {"reader": {}}},
        {"revision": 0},
        {"state": {}},
        {"lease": 0},
    ],
)
def test_damaged_storage(store: SQLiteControlStore, change: Any) -> None:
    admin = worker(store)
    op = operation(Mock())
    admin.install(op, ACCESS, deployment=DEPLOY)
    reg = admin.registry("reader")
    store.transact("org", NAME, lambda row, now: (dict(row or {}, **change), None))
    with pytest.raises(ConnectError, match="control_unavailable"):
        admin.report()
    assert reg.execute(NAME, ARGS).is_err()
    op.handler.assert_not_called()


def test_selector_only(store: SQLiteControlStore) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        worker(store).install(
            telegram(["123"]),
            {"reader": {"recipient": ["123"], "text": ["body"]}},
            deployment=DEPLOY,
        )
    assert store.rows("org") == []
