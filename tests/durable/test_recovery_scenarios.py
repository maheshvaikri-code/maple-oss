"""A lost provider acknowledgement across approval, replay and worker replacement."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from examples.durable_ticket import post_update
from maple.durable import Database, DurableClient, DurableError, DurableWorker

pytestmark = pytest.mark.durable


@pytest.mark.parametrize("policy", ["keyed", "opaque"])
def test_replay_preserves_uncertain_approved_ticket(
    durable_db: Database, tmp_path: Path, policy: str
) -> None:
    db = durable_db
    ws = "recovery-" + uuid4().hex
    db.grant(db.user, ws, "submitter")
    db.grant(db.user, ws, "operator")
    db.grant(db.user, ws, "worker", "ticket@1")
    db.grant("maple_test_approver", ws, "approver")
    approver = DurableClient(replace(db, user="maple_test_approver"), ws)
    steps: list[list[dict[str, object]]] = [
        [{"name": "classify", "policy": "pure"}],
        [{"name": "post", "policy": policy, "approval": True}],
        [{"name": "notify", "policy": "pure"}],
    ]
    db.define(ws, "ticket", "1", steps)
    request = ("request", "ticket", "1", "login", steps)
    receipt = DurableClient(db, ws).submit(*request)
    rid = receipt["run_id"]
    ledger = tmp_path / "tickets.sqlite"

    def post(payload: str, prior: dict, key: str) -> None:
        post_update(ledger, key, prior["classify"], opaque=policy == "opaque")
        raise TimeoutError("lost acknowledgement")

    handlers = {
        "classify": lambda payload, prior, key: "access",
        "post": post,
        "notify": lambda payload, prior, key: prior["post"],
    }
    with DurableWorker(db, ws, "first", "ticket", "1", handlers) as worker:
        assert worker.run_once()
        assert not worker.run_once()
        pending = approver.status(rid)
        assert pending["state"] == "awaiting_approval"
        approver.approve(rid, pending["revision"], "verified ticket")
        assert worker.run_once()

    client = DurableClient(db, ws)
    if policy == "keyed":
        # Even revoking permission for a retry cannot undo the first delivery.
        retry = client.status(rid)
        assert retry["tasks"][0]["state"] == "ready"
        held = approver.revoke(rid, retry["revision"], "suspend retries")
        client.cancel(rid, held["revision"], "withdraw request")

    paused = client.status(rid)
    assert paused["state"] == "needs_reconciliation"
    assert paused["tasks"][0]["state"] == "uncertain"
    history = client.history(rid)
    assert [e["principal"] for e in history if e["kind"] == "approve"] == [
        approver.db.user
    ]
    with DurableWorker(db, ws, "replacement", "ticket", "1", handlers) as worker:
        assert client.submit(*request) == receipt
        assert not worker.run_once()
        assert client.status(rid) == paused
        assert client.history(rid) == history

        with closing(sqlite3.connect(ledger)) as service:
            [(update_id, category)] = service.execute(
                "SELECT id, category FROM updates"
            )
            assert category == "access"
        client.resolve(rid, paused["revision"], "verified ticket ledger", update_id)
        if policy == "keyed":
            assert client.status(rid)["state"] == "cancelled"
            with pytest.raises(DurableError, match="RESULT_NOT_READY"):
                client.result(rid)
        else:
            assert worker.run_once()
            assert client.result(rid) == {"notify": update_id}
        assert not worker.run_once()

    with closing(sqlite3.connect(ledger)) as service:
        assert service.execute("SELECT count(*) FROM calls").fetchone() == (1,)
