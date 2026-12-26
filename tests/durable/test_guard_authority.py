"""Private authority invariants independent of the Python executor."""

import json
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry

pytestmark = pytest.mark.durable


@pytest.fixture
def authority(durable_db: Database):
    ws = "guard-" + uuid4().hex
    cap = "report@1"
    worker = replace(durable_db, user="maple_test_worker")
    submitter = replace(durable_db, user="maple_test_client")
    approver = replace(durable_db, user="maple_test_approver")
    durable_db.grant(worker.user, ws, "worker", cap)
    durable_db.grant(submitter.user, ws, "submitter")
    durable_db.grant(approver.user, ws, "approver")
    durable_db.grant(durable_db.user, ws, "operator")
    with durable_db._transaction() as cur:
        cur.execute(
            "INSERT INTO maple_v1.guard_plans(workspace,cap,fingerprint) VALUES (%s,%s,%s)",
            (ws, cap, "a" * 64),
        )

    def call(db, op, **body):
        return db.call(
            "guard_action", ws, cap, "run", op, json.dumps({"pin": "a" * 64, **body})
        )

    credentials = {
        "agent": "runner",
        "token": Registry(worker, ws).register("runner", [cap], ttl=120),
    }
    assert call(submitter, "submit", inputs={"amount": 1})
    return ws, call, credentials, worker, submitter, approver


def test_grants_and_reinstall(authority, durable_db):
    ws, call, credentials, worker, submitter, approver = authority
    durable_db.install()
    assert call(submitter, "submit", inputs={"amount": 1})
    with pytest.raises(DurableError, match="RUN_CONFLICT"):
        call(submitter, "submit", inputs={"amount": 2})
    with pytest.raises(DurableError, match="FORBIDDEN"):
        call(submitter, "claim", **credentials, ttl=10)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        call(worker, "approve", request_id="missing", ttl=30)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with approver._transaction() as cur:
            cur.execute(
                "SELECT inputs FROM maple_v1.guard_runs WHERE workspace=%s", (ws,)
            )
    assert call(approver, "status")["state"] == "ready"
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        call(worker, "claim", pin="b" * 64, **credentials, ttl=10)
    claim = call(worker, "claim", **credentials, ttl=15)
    auth = {**credentials, "generation": claim["generation"]}
    assert call(worker, "check", **auth)
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET expires=clock_timestamp() WHERE workspace=%s",
            (ws,),
        )
    new = call(worker, "claim", **credentials, ttl=15)
    assert new["generation"] > claim["generation"]
    for op in ["check", "dispatch", "publish"]:
        with pytest.raises(DurableError, match="STALE_LEASE"):
            call(worker, op, **auth)
    assert call(durable_db, "revoke")
    with pytest.raises(DurableError, match="POLICY_REVOKED"):
        call(worker, "dispatch", **credentials, generation=new["generation"])
    assert call(submitter, "status")["active"] is False


def test_retired_plan_still_allows_reconciliation(authority, durable_db):
    ws, call, credentials, worker, submitter, _ = authority
    claim = call(worker, "claim", **credentials, ttl=20)
    assert call(
        worker,
        "dispatch",
        generation=claim["generation"],
        **credentials,
        intent="run:0:pay",
    )
    call(durable_db, "revoke")
    with pytest.raises(DurableError, match="INVALID_RECOVERY"):
        call(durable_db, "sweep")
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET expires=clock_timestamp() WHERE workspace=%s",
            (ws,),
        )
    call(durable_db, "sweep")
    assert call(submitter, "status")["state"] == "needs_reconciliation"
    call(durable_db, "resolve", evidence="case-1")
    status = call(submitter, "status")
    assert status["state"] == "resolved"
    assert status["events"][-1]["evidence"] == "case-1"
    assert "amount" not in json.dumps(status["events"])


def test_unresolved_intent_never_qualifies_for_claim(authority, durable_db):
    ws, call, credentials, worker, _, _ = authority
    # Even an inconsistent restored row cannot qualify as ready with a live intent.
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET intent='run:0:pay' WHERE workspace=%s",
            (ws,),
        )
    with pytest.raises(DurableError, match="NOT_READY"):
        call(worker, "claim", **credentials, ttl=10)
