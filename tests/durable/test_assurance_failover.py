"""Fail closed on incomplete application evidence in the private failover lab."""

import os
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.durable import Database, DurableError
from tools import durable_failover_drill as drill


def test_candidate_receipt_mismatch_prevents_promotion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, candidate = Mock(spec=Database), Mock(spec=Database)
    target = drill._Watermark(1, 1, 100)
    run_id = "29becf93-7d96-4579-a17a-804ec9d69afd"
    receipts: dict[str, object] = {"first": {"run_id": run_id}}
    pair = drill._Lab(tmp_path, source, candidate, 5, 6, target, receipts)
    controller = drill.Controller(
        tmp_path, "a" * 32, drill._position(target), (run_id,)
    )
    monkeypatch.setattr(drill, "_streaming_pair", Mock(return_value=target))
    fence = Mock()
    monkeypatch.setattr(drill._Lab, "fence", fence)
    monkeypatch.setattr(drill._Lab, "held", Mock(return_value=True))
    promote, replay = Mock(), Mock()
    monkeypatch.setattr(drill._Lab, "promote", promote)
    monkeypatch.setattr(drill, "_replay", replay)

    def reconcile(node: Database, ledger: dict[str, object]) -> None:
        if node is candidate:
            replay.assert_called_once_with(candidate, target)
            assert ledger == receipts
            raise RuntimeError("receipt mismatch")

    monkeypatch.setattr(drill, "_reconcile", reconcile)
    if os.name != "posix":
        with pytest.raises(DurableError, match="UNSAFE_AUTHORITY"):
            controller.run(controller.token, pair)
        assert not list(tmp_path.iterdir())
        fence.assert_not_called()
        replay.assert_not_called()
        # The controller refused before replay. Exercise the adapter independently.
        with pytest.raises(RuntimeError, match="receipt mismatch"):
            pair.replay()
        promote.assert_not_called()
        return

    tmp_path.chmod(0o700)
    with pytest.raises(RuntimeError, match="receipt mismatch"):
        controller.run(controller.token, pair)
    promote.assert_not_called()
    with pytest.raises(DurableError, match="AUTHORIZATION_CONSUMED"):
        controller.run(controller.token, pair)


@pytest.mark.parametrize("dispatched", [True, False])
@pytest.mark.parametrize("fault", ["completed", "queued", "receipts", None])
def test_work_parity_before_and_after_dispatch(
    monkeypatch: pytest.MonkeyPatch, dispatched: bool, fault: str | None
) -> None:
    node, client = Mock(spec=Database), Mock()
    receipts: dict[str, object] = {"completed": {}, "queued": {}}
    reconcile = Mock()
    if fault == "receipts":
        reconcile.side_effect = RuntimeError("receipt mismatch")
    monkeypatch.setattr(drill, "_reconcile", reconcile)
    monkeypatch.setattr(drill, "_client", Mock(return_value=client))
    client.result.side_effect = lambda key: {"echo": "wrong" if key == fault else key}
    client.status.return_value = {"state": "running" if fault == "queued" else "queued"}

    def check() -> None:
        drill._check_work(node, receipts, "completed", "queued", dispatched=dispatched)

    if fault:
        with pytest.raises(RuntimeError, match="mismatch"):
            check()
    else:
        check()
    reconcile.assert_called_once_with(node, receipts)


def test_refusal_requires_expected_error() -> None:
    controller = Mock()
    controller.run.side_effect = DurableError("DATABASE_UNAVAILABLE")
    with pytest.raises(DurableError, match="DATABASE_UNAVAILABLE"):
        drill._refusal(controller, "0" * 32, Mock(), "STALE_REQUEST")
    controller.run.side_effect = None
    with pytest.raises(RuntimeError, match="unexpected authorization"):
        drill._refusal(controller, "0" * 32, Mock(), "STALE_REQUEST")
