"""Reject inconsistent delivery evidence before reporting recovery."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from examples.durable_ticket import post_update
from maple.durable import DurableError
from tools import durable_partition_drill as partition
from tools import durable_wire_cut_drill as wire


@pytest.mark.parametrize("fault", ["missing", "changed", "opaque", "extra"])
def test_provider_requires_two_deliveries_and_one_keyed_update(
    tmp_path: Path, fault: str
) -> None:
    ledger = tmp_path / "service.sqlite"
    post_update(ledger, "task", "access", False)
    if fault != "missing":
        key = "other" if fault == "changed" else "task"
        post_update(ledger, key, "access", fault == "opaque")
    if fault == "extra":
        post_update(ledger, "task", "access", False)
    with pytest.raises(RuntimeError, match="provider ledger"):
        partition._verify_provider(ledger, "task")


@pytest.mark.parametrize("accepted", ["renew_task", "finish_task"])
def test_stale_writes_invalidate_partition_result(accepted: str) -> None:
    old = Mock()
    if accepted == "finish_task":
        old.call.side_effect = [DurableError("STALE_LEASE"), None]
    with pytest.raises(RuntimeError, match=f"stale {accepted} accepted"):
        partition._reject_stale(old, ("lab", "one", "token", "task", "1"))


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("orphan", "uncommitted work survived"),
        ("replay", "identity changed"),
        ("conflict", "conflicting payload accepted"),
        ("duplicate", "duplicate work"),
    ],
)
def test_wire_evidence_mismatch_prevents_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str, reason: str
) -> None:
    receipt = {"run_id": "committed"}
    cut = Mock(side_effect=[{"run_id": "aborted"}, receipt])
    client = Mock()
    client.history.return_value = [{"kind": "accepted"}, {"kind": "queued"}]
    client.submit.side_effect = [
        {} if fault == "replay" else receipt,
        receipt if fault == "conflict" else DurableError("IDEMPOTENCY_CONFLICT"),
    ]
    counts = [0, int(fault == "orphan"), 2 if fault == "duplicate" else 1]
    dispatch = Mock()
    monkeypatch.setattr(wire, "_cut", cut)
    monkeypatch.setattr(wire, "_scalar", Mock(side_effect=counts))
    monkeypatch.setattr(wire, "_client", Mock(return_value=client))
    monkeypatch.setattr(wire, "_reconcile", Mock())
    monkeypatch.setattr(wire, "_dispatch", dispatch)
    with pytest.raises(RuntimeError, match=reason):
        wire._exercise(Mock(), tmp_path)
    dispatch.assert_not_called()
