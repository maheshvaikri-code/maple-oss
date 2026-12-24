"""Failover evidence must distinguish connection loss from stale leases."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from benchmarks import durable_failover as drill
from maple.durable import Database, DurableError


@pytest.mark.parametrize("partition", [True, False])
def test_drill_routes_each_batch(
    partition: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    default, isolated = Mock(), Mock()
    monkeypatch.setattr(drill, "_run", default)
    monkeypatch.setattr(drill, "_run_partition", isolated)
    drill._main(["--partition"] if partition else [])
    selected, unused = (isolated, default) if partition else (default, isolated)
    assert selected.call_args_list == [call(2), call(8)]
    unused.assert_not_called()


@pytest.fixture
def fault(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> drill._Partition:
    monkeypatch.setattr(drill, "_isolate", lambda path: nullcontext())
    monkeypatch.setattr(drill, "sleep", Mock())
    return drill._Partition(
        tmp_path / "endpoint",
        Mock(spec=Database),
        Mock(spec=Database),
        tmp_path / "started",
        tmp_path / "restored",
    )


def test_cut_requires_live_replacement(fault: drill._Partition) -> None:
    failure = Mock(side_effect=DurableError("DATABASE_UNAVAILABLE"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(fault.old, "call", failure)
        with pytest.raises(DurableError, match="PARTITION_TIMEOUT"):
            fault.cut("ws", "token", ["a", "b"], 0)
    assert failure.call_args_list == [
        call("renew_task", "ws", "lost", "token", key, 1, 15) for key in ("a", "b")
    ]
    assert not fault.restored.exists()


@pytest.mark.parametrize(
    ("error", "expected"),
    [(None, "ISOLATION_FAILED"), ("STALE_LEASE", "STALE_LEASE")],
)
def test_cut_requires_specific_refusal(
    fault: drill._Partition,
    monkeypatch: pytest.MonkeyPatch,
    error: str | None,
    expected: str,
) -> None:
    fault.started.touch()
    monkeypatch.setattr(
        fault.old, "call", Mock(side_effect=DurableError(error) if error else None)
    )
    with pytest.raises(DurableError, match=expected):
        fault.cut("ws", "token", ["task"], 0)
    assert not fault.restored.exists()


@pytest.mark.parametrize("operation", ["renew_task", "finish_task"])
def test_disconnect_is_not_stale_fencing(operation: str) -> None:
    db = Mock(spec=Database)
    db.call.side_effect = DurableError("DATABASE_UNAVAILABLE")
    with pytest.raises(DurableError, match="DATABASE_UNAVAILABLE"):
        drill._reject_stale(db, operation)
    db.call.side_effect = None
    with pytest.raises(DurableError, match="STALE_WRITE_ACCEPTED"):
        drill._reject_stale(db, operation)


@pytest.mark.parametrize("workers", [2, 8])
def test_independent_drill_runs_one_process_count(
    workers: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolated = Mock()
    monkeypatch.setattr(drill, "_run_partition", isolated)
    drill._main(["--independent", str(workers)])
    isolated.assert_called_once_with(workers, independent=True)


@pytest.mark.parametrize(
    "args", [["--independent", "1"], ["--independent", "2", "--partition"]]
)
def test_independent_drill_rejects_invalid_modes(args: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        drill._main(args)
    assert error.value.code == 2


def test_keep_each_fault_socket_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Simulate the helper leaving the refusal socket behind after restoration.
    # A second cut on the same path must preserve the first trial's evidence.
    endpoint = tmp_path / ".s.PGSQL.5432"
    offline = tmp_path / "offline"
    db = Mock(spec=Database)
    db.call.side_effect = DurableError("DATABASE_UNAVAILABLE")
    monkeypatch.setattr(drill, "_isolate", lambda path: nullcontext())
    monkeypatch.setattr(drill, "sleep", Mock())
    for trial in ("one", "two"):
        assert not offline.exists()
        offline.write_text(trial)
        cut = drill._Partition(
            endpoint,
            db,
            Mock(spec=Database),
            tmp_path / f"{trial}.started",
            tmp_path / f"{trial}.restored",
            single=True,
        )
        cut.started.touch()
        cut.cut("ws", "token", ["task"], 0)
        assert cut.restored.exists()
    for trial in ("one", "two"):
        assert (tmp_path / f"{trial}.fault").read_text() == trial


def test_require_all_100_trials_and_p99_under_budget() -> None:
    with pytest.raises(DurableError, match="RECOVERY_MISMATCH"):
        drill._summary({}, [15.0] * 99)
    drill._summary({}, [31.0, 30.0] + [15.0] * 98)
    with pytest.raises(DurableError, match="RECOVERY_BUDGET_EXCEEDED"):
        drill._summary({}, [31.0, 30.001] + [15.0] * 98)
