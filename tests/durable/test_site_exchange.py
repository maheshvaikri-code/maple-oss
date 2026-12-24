"""Independent CLI processes against a disposable mail workspace."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable.db import Database
from maple.durable.exchange import Exchange, Status, install_exchange

_CLIENT = "maple_test_client"
_WORKER = "maple_test_worker"


def _run(user: str, command: str, exercise: str, *args: str, error: str = "") -> str:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.site_exchange",
            command,
            "--exercise",
            exercise,
            "--client",
            _CLIENT,
            "--worker",
            _WORKER,
            *args,
        ],
        env={**os.environ, "MAPLE_PG_USER": user},
        capture_output=True,
        text=True,
        timeout=30,
    )
    if error:
        assert result.returncode == (2 if error == "INVALID_ARGUMENTS" else 1)
        assert not result.stdout
        assert json.loads(result.stderr) == {"error": error}
        return ""
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    receipt = json.loads(result.stdout)
    assert set(receipt) == {"request_id"}
    return str(receipt["request_id"])


def test_refuses_bad_arguments_before_connect() -> None:
    exercise = uuid4().hex
    _run(_CLIENT, "send", "private", error="INVALID_ARGUMENTS")
    _run(_CLIENT, "send", exercise, "--worker", _CLIENT, error="INVALID_ARGUMENTS")
    _run(_WORKER, "reply", exercise, error="INVALID_ARGUMENTS")
    _run(_CLIENT, "verify", exercise, "--request-id", "bad", error="INVALID_ARGUMENTS")
    _run(_CLIENT, "verify", exercise, "--help", error="INVALID_ARGUMENTS")


@pytest.fixture
def exercise(durable_db: Database) -> str:
    install_exchange(durable_db)
    exercise = uuid4().hex
    for login in (_CLIENT, _WORKER):
        durable_db.grant(login, "site_" + exercise, "worker", "continuity_mail")
    return exercise


def test_processes_and_duplicate_suppression(
    exercise: str, durable_db: Database
) -> None:
    worker = Exchange(replace(durable_db, user=_WORKER), "site_" + exercise)
    _run(_WORKER, "send", exercise, error="WRONG_LOGIN")
    assert not worker.pending()
    rid = _run(_CLIENT, "send", exercise)
    args = ("--request-id", rid)
    _run(_CLIENT, "verify", exercise, *args, error="NOT_COMPLETE")
    _run(_CLIENT, "reply", exercise, *args, error="WRONG_LOGIN")
    _run(
        _WORKER,
        "reply",
        exercise,
        "--request-id",
        str(uuid4()),
        error="REQUEST_MISMATCH",
    )
    assert _run(_WORKER, "reply", exercise, *args) == rid
    _run(_WORKER, "verify", exercise, *args, error="WRONG_LOGIN")
    assert _run(_CLIENT, "verify", exercise, *args) == rid
    assert _run(_CLIENT, "send", exercise) == rid
    assert not worker.pending()
    assert _run(_CLIENT, "verify", exercise, *args) == rid


def test_wrong_request_and_reply(exercise: str, durable_db: Database) -> None:
    client = Exchange(replace(durable_db, user=_CLIENT), "site_" + exercise)
    worker = Exchange(replace(durable_db, user=_WORKER), client.workspace)
    rid = client.submit(exercise, _WORKER, {"exercise": exercise})
    args = ("--request-id", rid)
    _run(_WORKER, "reply", exercise, *args, error="REQUEST_MISMATCH")
    assert client.status(rid) == Status(False, None)
    worker.reply(rid, {"request_id": rid})
    _run(_CLIENT, "verify", exercise, *args, error="RESULT_MISMATCH")
