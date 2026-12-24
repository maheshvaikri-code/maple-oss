"""Read-only, workspace-scoped inspection of durable receipts."""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from unittest.mock import create_autospec
from uuid import uuid4

import pytest

from maple.durable import Database, DurableClient, DurableError, DurableWorker
from maple.harness.receipt import inspect_run
from tests.durable import conftest

durable_db = conftest.durable_db


def test_inspection_limits_fields_and_uses_only_status() -> None:
    client = create_autospec(DurableClient, instance=True)
    client.workspace = "lab"
    rid = str(uuid4())
    task = dict(task_id=str(uuid4()), state="uncertain", policy="opaque", generation=1)
    safe = dict(
        run_id=rid, workspace="lab", state="needs_reconciliation", revision=3, stage=0
    )
    client.status.return_value = dict(
        **safe,
        principal="private",
        tasks=[dict(**task, agent_id="private", name="private", output="private")],
        next_action="Replay the request.",
    )

    report = inspect_run(client, rid)

    assert report == dict(**safe, tasks=[task], next_action=report["next_action"])
    assert "Do not retry" in report["next_action"]
    assert "verified success" in report["next_action"]
    assert len(client.method_calls) == 1
    client.status.assert_called_once_with(rid)


def test_invalid_identifiers_rejected_before_lookup() -> None:
    client = create_autospec(DurableClient, instance=True)
    client.workspace = "lab"
    with pytest.raises(DurableError, match="INVALID_RUN_ID"):
        inspect_run(client, "x" * 1000)
    client.workspace = "bad\0workspace"
    with pytest.raises(DurableError, match="INVALID_WORKSPACE"):
        inspect_run(client, str(uuid4()))
    client.status.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        {"state": "unknown"},
        {"state": "needs_reconciliation"},
        {"workspace": "different"},
        {"run_id": str(uuid4())},
        {"stage": 64},
        {"revision": True},
        {"tasks": []},
        {"tasks": [{}]},
    ],
)
def test_invalid_status_fails_closed(change: dict[str, Any]) -> None:
    client = create_autospec(DurableClient, instance=True)
    client.workspace = "lab"
    rid = str(uuid4())
    task = dict(task_id=str(uuid4()), state="ready", policy="pure", generation=0)
    status = dict(
        run_id=rid, workspace="lab", state="queued", revision=1, stage=0, tasks=[task]
    )
    client.status.return_value = {**status, **change}
    with pytest.raises(DurableError, match="INVALID_STATUS"):
        inspect_run(client, rid)


def test_status_task_limit() -> None:
    client = create_autospec(DurableClient, instance=True)
    client.workspace = "lab"
    rid = str(uuid4())
    tasks = [
        dict(task_id=str(uuid4()), state="completed", policy="pure", generation=1)
        for _ in range(16)
    ]
    client.status.return_value = dict(
        run_id=rid,
        workspace="lab",
        state="succeeded",
        revision=35,
        stage=63,
        tasks=tasks,
    )
    assert inspect_run(client, rid)["tasks"] == tasks
    tasks.append(tasks[0])
    with pytest.raises(DurableError, match="INVALID_STATUS"):
        inspect_run(client, rid)


@pytest.mark.durable
def test_permissions_and_reconciliation(durable_db: Database) -> None:
    ws = "inspect-" + uuid4().hex
    db = durable_db
    db.grant(db.user, ws, "submitter")
    db.grant(db.user, ws, "worker", "ticket@1")
    db.grant("maple_test_client", ws, "submitter")
    db.grant("maple_test_approver", ws, "approver")
    owner = DurableClient(db, ws)
    peer = DurableClient(replace(db, user="maple_test_client"), ws)
    reviewer = DurableClient(replace(db, user="maple_test_approver"), ws)
    steps = [[{"name": "post", "policy": "opaque", "approval": True}]]
    db.define(ws, "ticket", "1", steps)
    rid = owner.submit("request", "ticket", "1", "private", steps)["run_id"]

    for denied in (peer, replace(owner, workspace="lab")):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            inspect_run(denied, rid)
    before = owner.history(rid)
    report = inspect_run(reviewer, rid)
    assert report["state"] == "awaiting_approval"
    assert "independent" in report["next_action"]
    assert owner.history(rid) == before
    reviewer.approve(rid, report["revision"], "reviewed")

    def uncertain(payload: str, prior: Any, key: str) -> None:
        raise TimeoutError("private")

    with DurableWorker(db, ws, "worker", "ticket", "1", {"post": uncertain}) as worker:
        assert worker.run_once()
    before = owner.history(rid)
    report = inspect_run(owner, rid)
    assert report["state"] == "needs_reconciliation"
    assert report["tasks"][0]["state"] == "uncertain"
    assert "Do not retry" in report["next_action"]
    assert "private" not in str(report)
    assert owner.history(rid) == before
