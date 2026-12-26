"""Managed registry races, side-effect boundaries and local Observe evidence."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Event
from typing import Any, Type
from unittest.mock import Mock, patch

import pytest

from maple.connect import (
    ConnectError,
    ConnectorManager,
    CredentialStore,
    Limits,
    OAuthToken,
    ObserveSink,
    Operation,
    SQLiteAudit,
    business_reader,
    local_operations,
    telegram,
)
from maple.connect.__main__ import main
from maple.observe import Ledger

NAME = "stripe.read"
ARGS = {"resource": "chosen"}
ACCESS = {"reader": {"resource": ["chosen"]}}


def operation(handler: Any) -> Operation:
    return replace(business_reader("stripe", {"chosen": ("prod_1",)}), handler=handler)


def test_inventory_cli(capsys: Any) -> None:
    with patch.object(sys, "argv", ["connect", "inventory"]):
        assert main() == 0
        assert len(json.loads(capsys.readouterr().out)) == 195
    with patch.object(sys, "argv", ["connect", "inventory", "x" * 129]):
        assert main() == 3
        assert capsys.readouterr().err.strip() == "invalid"


@pytest.mark.parametrize(
    "access",
    [
        {"reader": {}},
        {"reader": {"resource": []}},
        {"reader": {"resource": "chosen"}},
        {"reader": {"resource": ["chosen"], "other": ["x"]}},
        {"reader": {"resource": ["a"] * 257}},
        {"reader": {"resource": ["a\n"]}},
        {"": {"resource": ["a"]}},
    ],
)
def test_bad_policy(access: Any) -> None:
    m = ConnectorManager("lab", audit=lambda *_: None)
    with pytest.raises(ConnectError, match="invalid"):
        m.install(operation(Mock()), access)
    assert m.report()["revision"] == 0


def test_resource_isolation_and_stale_registries(tmp_path: Path) -> None:
    approve = Mock(return_value=True)
    resolve = Mock(return_value="private-token")
    op = operation(Mock(return_value={"active": True}))
    audit = SQLiteAudit(tmp_path / "audit")
    m = ConnectorManager("lab", audit=audit, approve=approve, resolve=resolve)
    grants = {"reader": {"resource": ["chosen"]}, "second": {"resource": ["elsewhere"]}}
    m.install(op, grants)
    grants["reader"]["resource"].append("other")
    assert m.search("reader", "stripe")[0].credential is None
    assert not m.search("absent")
    registry = m.registry("reader")
    for actor, args in [
        ("reader", {"resource": "other"}),
        ("second", ARGS),
        ("absent", ARGS),
        ("reader", dict(ARGS, url="x")),
    ]:
        with pytest.raises(ConnectError):
            m.call(actor, NAME, args)
    approve.assert_not_called()
    resolve.assert_not_called()
    assert registry.execute(NAME, ARGS).unwrap() == {"active": True}
    resolve.assert_called_once_with("lab", "stripe")
    m.set_access(NAME, {})
    m.set_access(NAME, ACCESS)
    assert registry.execute(NAME, ARGS).is_err()
    newer = m.registry("reader")
    m.set_enabled(NAME, False)
    assert not m.search("reader")
    m.set_enabled(NAME, True)
    assert newer.execute(NAME, ARGS).is_err()
    before = m.registry("reader")
    m.remove(NAME)
    m.install(op, ACCESS)
    assert before.execute(NAME, ARGS).is_err()
    assert resolve.call_count == 1
    report = m.report()
    assert report["revision"] == 7
    report["changes"].clear()
    assert len(m.report()["changes"]) == 7
    for private in ("chosen", "private-token", "elsewhere", "reader"):
        assert private not in repr(report)
    assert "chosen" not in repr(audit.recent("lab"))


def test_custom_contract_opt_in_and_pause(tmp_path: Path) -> None:
    m = ConnectorManager("lab", audit=lambda *_: None)
    op = operation(Mock())
    for invalid in [replace(op, credential=None), replace(op, approval=False)]:
        with pytest.raises(ConnectError, match="invalid"):
            m.install(invalid, ACCESS, allow_custom=True)
    custom = replace(op, name="partner.read")
    with pytest.raises(ConnectError):
        m.install(custom, ACCESS)
    m.install(custom, ACCESS, allow_custom=True, enabled=False)
    assert m.report()["operations"][0]["contract_qualification"] == "unqualified"
    with pytest.raises(ConnectError):
        m.install(custom, ACCESS, allow_custom=True)
    local = local_operations(tmp_path)[0]
    (tmp_path / "catalog.csv").write_text("id,name\n7,Widget\n")
    m.install(local, {"reader": {"id": ["7"]}})
    assert m.call("reader", local.name, {"id": "7"})["name"] == "Widget"
    with pytest.raises(ConnectError, match="denied"):
        m.call("reader", local.name, {"id": "8"})


@pytest.mark.parametrize("stage", ["approval", "refresh"])
def test_disable_while_waiting(stage: str) -> None:
    entered = Event()
    release = Event()

    def wait(step: str) -> None:
        if step == stage:
            entered.set()
            assert release.wait(3)

    def approve(*args: Any) -> bool:
        wait("approval")
        return True

    def renew(*args: Any) -> OAuthToken:
        wait("refresh")
        return OAuthToken("new-token", "renewed", 9999)

    store = CredentialStore(clock=lambda: 50)
    store.oauth("lab", "stripe", OAuthToken("old-token", "original", 55), renew)
    handler = Mock()
    m = ConnectorManager("lab", audit=lambda *_: None, resolve=store, approve=approve)
    m.install(operation(handler), ACCESS)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(m.call, "reader", NAME, ARGS)
        try:
            assert entered.wait(3)
            m.set_enabled(NAME, False)
        finally:
            release.set()
        with pytest.raises(ConnectError, match="denied"):
            future.result(timeout=3)
    handler.assert_not_called()
    assert m.report()["operations"][0]["health"]["in_flight"] == 0
    if stage == "approval":
        assert store.status("lab", "stripe")["expires_at"] == 55


def test_rate_circuit_and_observe(tmp_path: Path, ledger_type: Type[Ledger]) -> None:
    now = 0
    ledger = ledger_type(tmp_path / "ledger", "lab")
    audit = SQLiteAudit(tmp_path / "audit")
    resolve = Mock(return_value="private-token")
    handler = Mock(side_effect=[RuntimeError("private-token"), {"active": True}])
    m = ConnectorManager(
        "lab",
        audit=audit,
        resolve=resolve,
        approve=lambda *_: True,
        observe=ObserveSink(ledger),
        clock=lambda: now,
    )
    m.install(
        operation(handler),
        ACCESS,
        limits=Limits(calls=1, window=10, failures=1, cooldown=5),
    )
    for now, code in [(0, "failed"), (2, "circuit_open"), (5, "rate_limited")]:
        with pytest.raises(ConnectError, match="^" + code + "$"):
            m.call("reader", NAME, ARGS)
    assert resolve.call_count == 1
    m.set_enabled(NAME, False)
    m.set_enabled(NAME, True)
    assert m.report()["operations"][0]["health"]["retry_after"] == 5
    now = 10
    assert m.call("reader", NAME, ARGS) == {"active": True}
    health = m.report()["operations"][0]["health"]
    assert health["state"] == "closed"
    assert (
        health["successes"]
        == health["failures"]
        == health["circuit_open"]
        == health["rate_limited"]
        == 1
    )
    events = ledger.read()
    outcomes = {e.trace_id: e.event_id.split(":")[0] for e in events}
    terminal = [r for r in audit.recent("lab") if r["event"] != "start"]
    assert [outcomes[r["request_id"]] for r in terminal] == [
        "success",
        "rate_limited",
        "circuit_open",
        "failed",
    ]
    assert [r["event"] for r in terminal] == ["success", "denied", "denied", "failed"]
    assert "private-token" not in repr(events) and "chosen" not in repr(events)


def test_audit_priority_and_no_retry() -> None:
    handler = Mock(return_value=True)
    sink = Mock(side_effect=ValueError("sensitive"))
    audit = Mock(side_effect=[OSError(), None, OSError(), None, None])
    m = ConnectorManager(
        "lab",
        audit=audit,
        resolve=lambda *_: "fixture",
        approve=lambda *_: True,
        observe=sink,
    )
    m.install(operation(handler), ACCESS)
    for count in [0, 1]:
        with pytest.raises(ConnectError, match="audit_unavailable"):
            m.call("reader", NAME, ARGS)
        assert handler.call_count == count
    assert m.call("reader", NAME, ARGS) is True
    assert m.report()["audit_failures"] == 2
    assert m.report()["observe_failures"] == 3
    assert handler.call_count == 2


def test_recipient_grant_precedes_approval() -> None:
    resolve = Mock()
    approve = Mock(return_value=False)
    m = ConnectorManager("lab", audit=lambda *_: None, resolve=resolve, approve=approve)
    op = telegram(["123", "456"])
    m.install(op, {"dispatcher": {"recipient": ["123"]}})
    for recipient in ("456", "123"):
        with pytest.raises(ConnectError, match="denied"):
            m.call("dispatcher", op.name, {"recipient": recipient, "text": "synthetic"})
    assert approve.call_count == 1
    resolve.assert_not_called()


def test_live_rotation_and_health() -> None:
    store = CredentialStore(clock=lambda: 100)
    store.rotate("lab", "stripe", "first-token")
    store.rotate("other", "stripe", "other-token")
    handler = Mock(return_value={"active": True})
    manager = ConnectorManager(
        "lab", audit=lambda *_: None, approve=lambda *_: True, resolve=store
    )
    manager.install(operation(handler), ACCESS)
    registry = manager.registry("reader")
    assert registry.execute(NAME, ARGS).is_ok()
    handler.assert_called_once_with(ARGS, "first-token")
    store.oauth(
        "lab",
        "stripe",
        OAuthToken("old-token", "refresh", 110),
        lambda *_: OAuthToken("fresh-token", "next", 300),
    )
    assert registry.execute(NAME, ARGS).is_ok()
    handler.assert_called_with(ARGS, "fresh-token")
    assert manager.report()["operations"][0]["health"]["condition"] == "healthy"
    store.revoke("lab", "stripe")
    assert registry.execute(NAME, ARGS).is_err()
    assert handler.call_count == 2
    assert manager.report()["operations"][0]["health"]["condition"] == "degraded"
