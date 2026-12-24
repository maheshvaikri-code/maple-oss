"""Reject incomplete shutdown, replay, or receipt evidence."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from tools import durable_reseed_drill as drill


@pytest.mark.parametrize("evidence", [None, [], [1, None, 2], [1, 1, 0], [1, True, 2]])
def test_missing_watermark_refuses_failover(
    evidence: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(drill, "_scalar", Mock(return_value=evidence))
    with pytest.raises(RuntimeError, match="WAL"):
        drill._watermark(Mock())


@pytest.mark.parametrize(
    "failure", ["stop", "alive", "pidfile", "lag", "receipt", "blocked"]
)
def test_unsafe_failover_never_promotes(
    failure: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pidfile = tmp_path / "postmaster.pid"
    pidfile.write_text("12345\n")

    def command(*args: str) -> None:
        assert args[-1] == "stop"
        if failure == "stop":
            raise TimeoutError
        if failure != "pidfile":
            pidfile.unlink()

    monkeypatch.setattr(drill, "_command", command)
    monkeypatch.setattr(
        drill.os,
        "kill",
        Mock(side_effect=None if failure == "alive" else ProcessLookupError),
    )
    monkeypatch.setattr(
        drill,
        "_replay",
        Mock(side_effect=RuntimeError("lag") if failure == "lag" else None),
    )
    reconcile = Mock(
        side_effect=RuntimeError("receipt") if failure == "receipt" else None
    )
    monkeypatch.setattr(drill, "_reconcile", reconcile)
    report = Mock(return_value=Mock(blockers=("REPLAY_UNCONFIRMED",)))
    monkeypatch.setattr(drill, "promotion_report", report)
    with pytest.raises(TimeoutError if failure == "stop" else RuntimeError):
        drill._failover(
            tmp_path,
            tmp_path / "peer",
            Mock(),
            drill._Watermark(1, 1, 10),
            {"first": {"run_id": "id"}},
        )
    assert reconcile.call_count == int(failure in {"receipt", "blocked"})
    if failure == "blocked":
        assert report.call_args.kwargs["required_lsn"] == "0/A"
        assert report.call_args.kwargs["receipt_ids"] == ("id",)


@pytest.mark.parametrize(
    "observed", [None, [1, 1, 9], [1, 2, 12], [2, 1, 10], [1, 1, None]]
)
def test_only_same_cluster_and_timeline_through_commit_can_replay(
    observed: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(drill, "_scalar", Mock(return_value=observed))
    monkeypatch.setattr(drill, "monotonic", Mock(side_effect=[0, 1, 20]))
    monkeypatch.setattr(drill, "sleep", Mock())
    with pytest.raises(RuntimeError):
        drill._replay(Mock(), drill._Watermark(1, 1, 10))


@pytest.mark.parametrize("timeline", [None, 1, True])
def test_streaming_peer_must_follow_promoted_timeline(
    timeline: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(drill, "_require_sync", Mock())
    monkeypatch.setattr(drill, "_scalar", Mock(side_effect=[[1, 2, 10], timeline]))
    with pytest.raises(RuntimeError, match="receiver timeline"):
        drill._streaming_pair(Mock(), Mock())


def test_empty_ledger_stops_before_fencing(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="missing receipt"):
        drill._failover(
            tmp_path, tmp_path / "peer", Mock(), drill._Watermark(1, 1, 10), {}
        )


@pytest.mark.parametrize("marker", ["postmaster.pid", "standby.signal"])
def test_reseed_requires_stopped_promoted_source(tmp_path: Path, marker: str) -> None:
    (tmp_path / marker).touch()
    fresh = tmp_path / "fresh"
    with pytest.raises(RuntimeError, match="stopped"):
        drill._reseed(tmp_path, fresh)
    assert not fresh.exists()


@pytest.mark.parametrize("history", ["", "2 0/B wrong", "1 0/9 behind", "1 0/D ahead"])
def test_history_must_fork_after_receipt_before_current_wal(
    tmp_path: Path, history: str
) -> None:
    (tmp_path / "pg_wal").mkdir()
    (tmp_path / "pg_wal" / "00000002.history").write_text(history)
    with pytest.raises(RuntimeError, match="timeline"):
        drill._ancestry(
            tmp_path, drill._Watermark(1, 1, 10), drill._Watermark(1, 2, 12)
        )
