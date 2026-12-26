# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Offline qualification and local Observe integration."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any, Type

import pytest

from maple.connect import ConnectError, developer, local_operations, telegram
from maple.connect.reporting import ObserveSink, compatibility, connector_inventory
from maple.observe import Ledger


def test_invalid_reporting_inputs_leave_ledger_empty(
    tmp_path: Path, ledger_type: Type[Ledger]
) -> None:
    ledger = ledger_type(tmp_path / "events", "org")
    sink = ObserveSink(ledger)
    duration: Any
    for tenant, actor, event, request, duration in [
        ("other", "agent", "success", "r", 0),
        ("org", "bad actor", "failed", "r", 0),
        ("org", "agent", "start", "r", 0),
        ("org", "agent", "failed", "r" * 129, 0),
        ("org", "agent", "failed", "r", -1),
        ("org", "agent", "failed", "r", None),
    ]:
        with pytest.raises(ConnectError, match="^invalid$"):
            sink(tenant, actor, "catalog.lookup", event, request, duration)
    with pytest.raises(ConnectError, match="^invalid$"):
        ObserveSink(ledger, "bad producer")
    assert ledger.read() == []


def test_inventory_detached_sorted_search() -> None:
    inventory = connector_inventory()
    names = [row["operation"] for row in inventory]
    assert names == sorted(set(names))
    assert len(names) == 195
    assert {row["qualification"] for row in inventory} == {"synthetic"}
    assert len(connector_inventory("MESSAGING")) == 17
    matches = connector_inventory("chat")
    assert sum(row["category"] == "chat" for row in matches) == 5
    assert "chatwoot.read" in [row["operation"] for row in matches]
    assert connector_inventory("Amazon S3")[0]["operation"] == "s3.read"
    assert connector_inventory("unknown.operation") == []
    row = connector_inventory("telegram.send")[0]
    assert row == dict(
        operation="telegram.send",
        category="mobile",
        family="messaging",
        fields=["recipient", "text"],
        approval=True,
        qualification="synthetic",
    )
    fields = row["fields"]
    assert isinstance(fields, list)
    fields.clear()
    assert connector_inventory("telegram.send")[0]["fields"] == ["recipient", "text"]
    with pytest.raises(ConnectError, match="^invalid$"):
        connector_inventory("a" * 129)


def test_compatibility_checks_shape_independently_of_alias_or_handler(
    tmp_path: Path,
) -> None:
    op = telegram(["123456"], credential="host.alias")
    public = developer("pypi", {"approved": ("sample", "1.0")})
    for contract in [op, public, *local_operations(tmp_path)]:
        assert compatibility(contract) == "compatible"
        assert (
            compatibility(replace(contract, approval=not contract.approval))
            == "incompatible"
        )
        assert compatibility(replace(contract, fields=("different",))) == "incompatible"
    assert compatibility(replace(op, credential=None)) == "incompatible"
    assert compatibility(replace(public, credential="extra")) == "incompatible"
    assert compatibility(replace(op, name="partner.send")) == "custom"


def test_terminal_events_concurrently_preserve_outcomes_only(
    tmp_path: Path, ledger_type: Type[Ledger]
) -> None:
    ledger = ledger_type(tmp_path / "events", "org")
    sink = ObserveSink(ledger)
    statuses = dict(
        success="ok",
        denied="denied",
        invalid="error",
        failed="error",
        busy="denied",
        circuit_open="denied",
        rate_limited="denied",
        audit_unavailable="error",
    )

    def emit(outcome: str) -> None:
        sink("org", "agent", "private.content", outcome, "trace", 7)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(emit, statuses))
    rows = ledger.read()
    assert {e.event_id.split(":")[0]: e.status for e in rows} == statuses
    for e in rows:
        assert (e.kind, e.agent, e.trace_id, e.duration_ms, e.producer, e.tool) == (
            "tool",
            "agent",
            "trace",
            7,
            "connect",
            "custom",
        )
    assert b"private.content" not in (tmp_path / "events").read_bytes()


def test_long_ids_are_distinct_even_from_their_encoded_forms(
    tmp_path: Path, ledger_type: Type[Ledger]
) -> None:
    first, second = "a" * 128, "a" * 127 + "b"
    mapped = ObserveSink.identifier(first)
    ledger = ledger_type(tmp_path / "events", mapped, capacity=1)
    sink = ObserveSink(ledger, "host")
    for other in (second, mapped):
        with pytest.raises(ConnectError, match="^invalid$"):
            sink(other, first, "telegram.send", "success", second, 3)
    sink(first, first, "telegram.send", "success", second, 3)
    with pytest.raises(ConnectError, match="^observe_unavailable$"):
        sink(first, first, "telegram.send", "success", first, 3)
    (event,) = ledger.read()
    assert event.agent == mapped != event.trace_id == ObserveSink.identifier(second)
    assert event.tool == "telegram.send"
    assert event.producer == "host"
