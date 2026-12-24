"""Checks for the bounded, light-load soak command."""

from __future__ import annotations

import json

import pytest

from benchmarks import durable_soak
from maple.durable.db import Database, DurableError


@pytest.mark.parametrize(
    "args",
    [
        ["--samples", "0"],
        ["--samples", "1441"],
        ["--interval-seconds", "0"],
        ["--interval-seconds", "61"],
    ],
)
def test_soak_refuses_out_of_bounds(args: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        durable_soak._main(args)
    assert exc.value.code == 2


@pytest.mark.parametrize("flag,host", [("0", ""), ("1", "db.example")])
def test_soak_rejects_nonlab_endpoints(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    flag: str,
    host: str,
) -> None:
    monkeypatch.setenv("MAPLE_TEST_POSTGRES", flag)
    monkeypatch.setenv("MAPLE_PG_USER", "owner")
    monkeypatch.setenv("MAPLE_PG_DATABASE", "test")
    monkeypatch.setenv("MAPLE_PG_SOCKET", "/invalid")
    monkeypatch.setenv("MAPLE_PG_HOST", host)
    assert durable_soak._main([]) == 1
    assert (
        json.loads(capsys.readouterr().out)["error"] == "LOCAL_TEST_DATABASE_REQUIRED"
    )


def test_soak_overrun_never_catches_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(durable_soak, "monotonic", lambda: 21.0)
    with pytest.raises(DurableError, match="MISSED_DEADLINE"):
        durable_soak._wait_until(10.0)


@pytest.mark.durable
def test_soak_private_database(
    durable_db: Database, capsys: pytest.CaptureFixture[str]
) -> None:
    assert durable_soak._main(["--samples", "2", "--interval-seconds", "1"]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [r["event"] for r in rows] == ["start", "progress", "progress", "complete"]
    assert len({r["run_id"] for r in rows[1:3]}) == 2
    assert rows[-1]["elapsed_seconds"] >= 2
    assert rows[-1]["verified"] == 2
    assert rows[-1]["profile"] == "light"
