"""Deterministic load mix and independent receipt oracle. No PostgreSQL needed."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import pytest

from benchmarks.durable_load import _audit, _case, _ledger, _main, _payload, _quantiles
from maple.durable.db import Database, DurableError


def test_accounting_mix() -> None:
    cases = [_case(i, 10000) for i in range(10000)]
    assert Counter(kind for _, kind in cases) == {
        "new": 6000,
        "duplicate": 1000,
        "conflict": 1000,
        "lost": 1000,
        "recover": 1000,
    }
    assert len({key for key, _ in cases}) == 7000
    for i, (key, kind) in enumerate(cases):
        if kind in {"duplicate", "recover", "conflict"}:
            assert key == cases[i - 1][0]
    for count in range(1, 11):
        assert _case(count - 1, count)[1] != "lost"
    assert len(json.dumps(_payload("1")).encode()) == 4096


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [("a", "wrong", "succeeded", "a", 1)],
        [("a", "id", "failed", "a", 1)],
        [("a", "id", "succeeded", "b", 1)],
        [("a", "id", "succeeded", "a", None)],
        [("b", "id", "succeeded", "b", 1)],
        [("a", "id", "succeeded", "a", 1)] * 2,
    ],
)
def test_reject_bad_outcomes(rows: list[tuple[object, ...]]) -> None:
    with closing(sqlite3.connect(":memory:")) as ledger:
        _ledger(ledger)
        ledger.execute("INSERT INTO receipts VALUES ('a','id',1,NULL)")
        with pytest.raises(DurableError):
            _audit(ledger, rows)


def test_nearest_rank_percentiles() -> None:
    with closing(sqlite3.connect(":memory:")) as ledger:
        _ledger(ledger)
        rows = []
        for i in range(1, 101):
            key = str(i)
            ledger.execute("INSERT INTO receipts VALUES (?,?,?,NULL)", (key, key, i))
            rows.append((key, key, "succeeded", key, i * 2))
        _audit(ledger, rows)
        assert _quantiles(ledger, "receipt") == {"p50": 50, "p95": 95, "p99": 99}
        assert _quantiles(ledger, "start") == {"p50": 100, "p95": 190, "p99": 198}


@pytest.mark.parametrize(
    "args",
    [
        ["--count", "0"],
        ["--seconds", "86401"],
        ["--step-ms", "-1"],
        ["--workers", "65"],
        ["--drain-seconds", "0"],
        ["--rate", "0"],
        ["--seconds", "1", "--count", "1"],
    ],
)
def test_argument_bounds(args: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        _main(args)
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "arg", [["--progress-seconds", "301"], ["--reserve-gib", "-1"]]
)
def test_progress_bounds(arg: list[str]) -> None:
    with pytest.raises(SystemExit):
        _main(arg)


def test_disk_reserve(tmp_path: Path) -> None:
    from benchmarks.durable_load import _check_reserve

    assert _check_reserve(tmp_path, 0) > 0
    with pytest.raises(DurableError, match="DISK_RESERVE"):
        _check_reserve(tmp_path, 2**40)


@pytest.mark.durable
def test_progress_and_drain(
    durable_db: Database, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        _main(
            [
                "--count",
                "10",
                "--step-ms",
                "0",
                "--workers",
                "2",
                "--progress-seconds",
                "1",
            ]
        )
        == 0
    )
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert records[0]["event"] == "progress"
    assert records[0]["active_runs"] == records[0]["calls"] == 0
    assert records[-1]["succeeded"] == 7


@pytest.mark.parametrize("delay", [-1, float("inf"), float("nan")])
def test_unusable_start_delay_is_rejected(delay: float) -> None:
    with closing(sqlite3.connect(":memory:")) as ledger:
        _ledger(ledger)
        ledger.execute("INSERT INTO receipts VALUES ('a','id',1,NULL)")
        with pytest.raises(DurableError, match="BAD_OUTCOME"):
            _audit(ledger, [("a", "id", "succeeded", "a", delay)])


@pytest.mark.parametrize(
    "slow_receipts,slow_starts,rate,code",
    [(5, 1, 25, 0), (6, 1, 25, 1), (5, 2, 25, 1), (6, 2, 140, 0)],
)
def test_strict_reference_latency_gate(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    slow_receipts: int,
    slow_starts: int,
    rate: int,
    code: int,
) -> None:
    from benchmarks import durable_load

    def workload(
        args: object, conn: sqlite3.Connection, workspace: str
    ) -> dict[str, int]:
        for i in range(100):
            # Both sides round to the same value in the human report.
            receipt = 250 if i < slow_receipts else 249.9999
            start = 2000 if i < slow_starts else 1999.9999
            conn.execute(
                "INSERT INTO receipts VALUES (?,?,?,?)", (i, i, receipt, start)
            )
        return {"succeeded": 100, "missed": 0}

    monkeypatch.setattr(durable_load, "_run", workload)
    monkeypatch.setattr(durable_load.tempfile, "mkdtemp", lambda prefix: str(tmp_path))
    assert _main(["--seconds", "4", "--rate", str(rate)]) == code
    result = json.loads(capsys.readouterr().out)
    assert result["succeeded"] == 100
    if code:
        assert result["error"] == "LATENCY_TARGET_MISSED"
    else:
        assert "error" not in result


@pytest.mark.durable
def test_retried_task_cannot_supply_reference_latency(
    durable_db: Database, capsys: pytest.CaptureFixture[str]
) -> None:
    from benchmarks.durable_load import _rows

    assert _main(["--count", "1"]) == 0
    report = json.loads(capsys.readouterr().out)
    with durable_db._transaction() as cur:
        cur.execute(
            """UPDATE maple_v1.tasks SET generation=2 WHERE run_id IN
               (SELECT run_id FROM maple_v1.runs WHERE workspace=%s)""",
            (report["workspace"],),
        )
    with closing(sqlite3.connect(":memory:")) as ledger:
        _ledger(ledger)
        with pytest.raises(DurableError, match="BAD_OUTCOME"):
            _audit(ledger, _rows(durable_db, report["workspace"]))
