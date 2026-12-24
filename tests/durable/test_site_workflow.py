"""Independent site processes on an opt-in isolated authority."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import replace
from unittest.mock import patch
from uuid import uuid4

import pytest

from maple.durable import Database, DurableClient, DurableWorker
from tools import site_workflow

_CLIENT = "maple_test_client"
_WORKER = "maple_test_worker"
_PLAN = [[{"name": "echo", "policy": "pure"}]]


def _run(
    user: str,
    command: str,
    exercise: str,
    *args: str,
    error: str = "",
    marker: str = "node_a",
) -> dict[str, str]:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.site_workflow",
            command,
            "--exercise",
            exercise,
            "--client",
            _CLIENT,
            "--worker",
            _WORKER,
            "--marker",
            marker,
            *args,
        ],
        env={**os.environ, "MAPLE_PG_USER": user},
        capture_output=True,
        text=True,
        timeout=30,
    )
    if error:
        assert result.returncode != 0
        assert not result.stdout
        assert json.loads(result.stderr) == {"error": error}
        return {}
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    return dict(json.loads(result.stdout))


def test_bad_arguments_and_wrong_identity_before_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAPLE_PG_DATABASE", "unused")
    _run(_CLIENT, "submit", "../lab", error="INVALID_ARGUMENTS")
    _run(
        _CLIENT,
        "submit",
        uuid4().hex,
        "--password",
        "private",
        error="INVALID_ARGUMENTS",
    )
    _run(_CLIENT, "submit", uuid4().hex, "--worker", _CLIENT, error="INVALID_ARGUMENTS")
    _run(_WORKER, "submit", uuid4().hex, error="WRONG_LOGIN")
    _run(_CLIENT, "work", uuid4().hex, "--task-id", str(uuid4()), error="WRONG_LOGIN")
    _run(_CLIENT, "verify", uuid4().hex, error="INVALID_ARGUMENTS")
    for flag in ("-h", "--help"):
        _run(_CLIENT, "verify", uuid4().hex, flag, error="INVALID_ARGUMENTS")


@pytest.fixture
def exercise(durable_db: Database) -> str:
    exercise = uuid4().hex
    workspace = "site_" + exercise
    durable_db.define(workspace, "site_echo", "1", _PLAN)
    durable_db.grant(_CLIENT, workspace, "submitter")
    durable_db.grant(_WORKER, workspace, "worker", "site_echo@1")
    return exercise


def test_processes_and_read_only_verification(
    durable_db: Database, exercise: str
) -> None:
    client = DurableClient(replace(durable_db, user=_CLIENT), "site_" + exercise)
    _run(_WORKER, "work", exercise, "--task-id", str(uuid4()), error="NO_WORK")
    _run(_CLIENT, "verify", exercise, "--run-id", str(uuid4()), error="FORBIDDEN")
    receipt = _run(_CLIENT, "submit", exercise)
    run_id = receipt["run_id"]
    expected = ("--run-id", run_id)
    assert client.status(run_id)["state"] == "queued"
    _run(_CLIENT, "verify", exercise, *expected, error="NOT_COMPLETE")
    _run(_CLIENT, "replay", exercise, "--run-id", str(uuid4()), error="FORBIDDEN")
    _run(_WORKER, "work", exercise, "--task-id", receipt["task_id"])
    history = client.history(run_id)
    for command in ("replay", "verify"):
        assert _run(_CLIENT, command, exercise, *expected) == receipt
    _run(
        _CLIENT, "verify", exercise, *expected, marker="node_b", error="WORKER_MISMATCH"
    )
    assert client.history(run_id) == history
    assert [event["kind"] for event in history] == [
        "accepted",
        "queued",
        "claimed",
        "completed",
        "succeeded",
    ]
    _run(_WORKER, "work", exercise, "--task-id", receipt["task_id"], error="NO_WORK")


def test_wrong_task_not_reported_as_success(exercise: str) -> None:
    receipt = _run(_CLIENT, "submit", exercise)
    _run(_WORKER, "work", exercise, "--task-id", str(uuid4()), error="TASK_MISMATCH")
    _run(
        _CLIENT, "verify", exercise, "--run-id", receipt["run_id"], error="NOT_COMPLETE"
    )


def test_bad_result(durable_db: Database, exercise: str) -> None:
    receipt = _run(_CLIENT, "submit", exercise)
    with DurableWorker(
        replace(durable_db, user=_WORKER),
        "site_" + exercise,
        "node_a",
        "site_echo",
        "1",
        {"echo": lambda *_: "private"},
    ) as worker:
        assert worker.run_once()
    _run(
        _CLIENT,
        "verify",
        exercise,
        "--run-id",
        receipt["run_id"],
        error="RESULT_MISMATCH",
    )


def test_verify_never_submits(exercise: str, monkeypatch: pytest.MonkeyPatch) -> None:
    receipt = _run(_CLIENT, "submit", exercise)
    _run(_WORKER, "work", exercise, "--task-id", receipt["task_id"])
    monkeypatch.setenv("MAPLE_PG_USER", _CLIENT)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "site_workflow",
            "verify",
            "--exercise",
            exercise,
            "--client",
            _CLIENT,
            "--worker",
            _WORKER,
            "--marker",
            "node_a",
            "--run-id",
            receipt["run_id"],
        ],
    )
    with patch.object(DurableClient, "submit") as submit:
        assert site_workflow.main() == 0
        submit.assert_not_called()
