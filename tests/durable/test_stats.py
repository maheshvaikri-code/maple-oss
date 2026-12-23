"""Workspace gauges over a private live PostgreSQL authority."""

from __future__ import annotations

import json
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable import cli
from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry
from maple.monitoring.metrics import MetricsRegistry

pytestmark = pytest.mark.durable


@pytest.fixture
def operator(durable_db: Database) -> DurableClient:
    ws = "stats-" + uuid4().hex
    durable_db.grant("maple_test_client", ws, "operator")
    durable_db.grant("maple_test_client", ws, "submitter")
    return DurableClient(replace(durable_db, user="maple_test_client"), ws)


def test_statistics_scoped_to_operator(
    durable_db: Database,
    operator: DurableClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = operator.workspace
    durable_db.grant("maple_test_worker", ws, "worker", "ticket@1")
    durable_db.grant("maple_test_approver", ws, "approver")
    durable_db.grant("maple_test_client", ws + "-other", "submitter")
    for user in ("maple_test_worker", "maple_test_approver"):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            replace(durable_db, user=user).call("runtime_stats", ws)
    monkeypatch.setenv("MAPLE_PG_USER", operator.db.user)
    assert cli.main(["--workspace", ws + "-other", "stats"]) == 1
    assert json.loads(capsys.readouterr().err) == {"error": "FORBIDDEN"}
    assert cli.main(["--workspace", ws, "stats"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "active_runs": 0,
        "awaiting_approval": 0,
        "expired_leases": 0,
        "live_agents": 0,
        "oldest_approval_seconds": 0,
        "oldest_eligible_seconds": 0,
        "ready_depth": 0,
        "retry_exhausted": 0,
        "unresolved_effects": 0,
    }


def test_statistics_queue_and_approval_age(
    durable_db: Database, operator: DurableClient
) -> None:
    ws = operator.workspace
    steps = [[{"name": "ask", "policy": "pure", "approval": True}]]
    durable_db.define(ws, "ask", "1", steps)
    approval = operator.submit("a", "ask", "1", {}, steps)["run_id"]
    group: list[list[dict[str, object]]] = [
        [
            {"name": "ready", "policy": "pure"},
            {"name": "later", "policy": "pure", "delay_seconds": 3600},
        ]
    ]
    durable_db.define(ws, "fork", "1", group)
    fork = operator.submit("b", "fork", "1", {}, group)["run_id"]
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.events SET occurred_at=now()-interval '2 minutes' "
            "WHERE run_id=%s AND kind='awaiting_approval'",
            (approval,),
        )
        cur.execute(
            "UPDATE maple_v1.tasks SET available_at=now()-interval '1 minute' "
            "WHERE run_id=%s AND name='ready'",
            (fork,),
        )
    metrics = MetricsRegistry()
    metrics.register("durable", operator.get_statistics)
    gauges = {s.name: s.value for s in metrics.collect()}
    assert gauges["maple_durable_active_runs"] == 2
    assert gauges["maple_durable_awaiting_approval"] == 1
    assert gauges["maple_durable_ready_depth"] == 1
    assert gauges["maple_durable_oldest_eligible_seconds"] >= 60
    assert gauges["maple_durable_oldest_approval_seconds"] >= 120
    durable_db.grant("maple_test_approver", ws, "approver")
    reviewer = DurableClient(replace(durable_db, user="maple_test_approver"), ws)
    reviewer.approve(approval, operator.status(approval)["revision"], "reviewed")
    stats = operator.get_statistics()
    assert stats["awaiting_approval"] == stats["oldest_approval_seconds"] == 0
    assert stats["ready_depth"] == 2
    for rid in (approval, fork):
        operator.cancel(rid, operator.status(rid)["revision"], "end drill")
    assert not any(operator.get_statistics().values())


@pytest.mark.parametrize("policy", ["opaque", "keyed", "pure"])
def test_statistics_lost_worker(
    durable_db: Database, operator: DurableClient, policy: str
) -> None:
    ws = operator.workspace
    durable_db.grant(durable_db.user, ws, "worker", "ticket@1")
    registry = Registry(durable_db, ws)
    token = registry.register("w", ["ticket@1"])
    steps = [[{"name": "post", "policy": policy}]]
    durable_db.define(ws, "ticket", "1", steps)
    rid = operator.submit("a", "ticket", "1", {}, steps)["run_id"]
    args = (ws, "w", token, "ticket@1", 30, '["post"]')
    for attempt in range(1 if policy == "opaque" else 3):
        claim = durable_db.call("claim_task", *args)
        assert claim
        if attempt:
            assert claim["recovery_seconds"] >= 1
        else:
            assert claim["recovery_seconds"] is None
        assert operator.get_statistics()["expired_leases"] == 0
        with durable_db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.tasks SET lease_until=now()-interval '1 second' "
                "WHERE run_id=%s",
                (rid,),
            )
        stats = operator.get_statistics()
        assert stats["live_agents"] == stats["expired_leases"] == 1
        assert stats["ready_depth"] == 0
    assert durable_db.call("claim_task", *args) is None
    registry.withdraw("w", token)
    stats = operator.get_statistics()
    assert stats["live_agents"] == stats["expired_leases"] == 0
    assert stats["unresolved_effects"] == int(policy != "pure")
    assert stats["retry_exhausted"] == int(policy != "opaque")
