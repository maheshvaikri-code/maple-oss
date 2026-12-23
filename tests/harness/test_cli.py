"""Harness CLI through the published entry point."""

from __future__ import annotations

import json
import sys
from typing import Any
from uuid import uuid4

import pytest

from maple.cli import main
from maple.durable import DurableClient


@pytest.mark.parametrize(
    "args,code,reason,spent",
    [
        ([], 1, "approval_denied", 1),
        (["--approve"], 0, "passed", 2),
        (["--approve", "--max-cost", "1"], 1, "cost_limit", 1),
        (["--max-cost", "0"], 1, "cost_limit", 0),
    ],
)
def test_ticket(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    code: int,
    reason: str,
    spent: int,
) -> None:
    monkeypatch.setattr(sys, "argv", ["maple", "harness", "run", *args])
    assert main() == code
    data = json.loads(capsys.readouterr().out)
    assert (data["reason"], data["spent"]) == (reason, spent)
    assert data["attempted_tools"] == ["classify", "post"][:spent]


def test_offline_suite(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["maple", "harness", "test"])
    monkeypatch.setenv("MAPLE_PG_HOST", "invalid")
    assert main() == 0
    data = json.loads(capsys.readouterr().out)
    assert data["passed"]
    assert set(data["cases"]) == {
        "approved",
        "withheld",
        "budget",
        "tool_error",
        "wrong_output",
    }


@pytest.mark.parametrize(
    "args",
    [
        ["run", "--app"],
        ["run", "--max-cost", "-1"],
        ["run", "--max-cost", str(2**53)],
        ["inspect"],
        ["test", "--unknown", "secret"],
    ],
)
def test_invalid_arguments(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["maple", "harness", *args])
    assert main() == 2
    captured = capsys.readouterr()
    assert not captured.out and "secret" not in captured.err
    assert json.loads(captured.err)["error"] == "INVALID_ARGUMENT"


def test_read_authorized_status(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rid = str(uuid4())
    monkeypatch.setattr(
        sys, "argv", ["maple", "harness", "inspect", "--workspace", "lab", rid]
    )
    monkeypatch.setenv("MAPLE_PG_USER", "test")
    monkeypatch.setenv("MAPLE_PG_DATABASE", "lab")

    def status(client: DurableClient, run_id: str) -> dict[str, Any]:
        assert client.workspace == "lab" and run_id == rid
        return dict(
            run_id=rid,
            workspace="lab",
            stage=0,
            revision=1,
            state="running",
            payload="sensitive",
            tasks=[
                dict(task_id=str(uuid4()), state="leased", policy="pure", generation=1)
            ],
        )

    monkeypatch.setattr(DurableClient, "status", status)
    assert main() == 0
    raw = capsys.readouterr().out
    assert "sensitive" not in raw and json.loads(raw)["run_id"] == rid


def test_drill_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from maple.harness import drill

    def fail() -> None:
        raise OSError("secret")

    monkeypatch.setattr(sys, "argv", ["maple", "harness", "drill"])
    monkeypatch.setattr(drill, "run_drill", fail)
    assert main() == 1
    err = capsys.readouterr().err
    assert "secret" not in err and json.loads(err)["error"] == "DRILL_FAILED"
