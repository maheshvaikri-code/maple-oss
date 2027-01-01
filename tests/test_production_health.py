"""Polling and release authority checks against disposable PostgreSQL."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from maple.durable import Database, DurableError
from maple.durable.registry import Registry
from tests import test_production_gate
from tests.test_production_gate import FIRST, SECOND, WS
from tools._production_gate import control, install
from tools._production_health import alerts, report
from tools.production_health import main

owner = test_production_gate.owner
EMPTY = dict(
    queued=0,
    running=0,
    waiting=0,
    failed=0,
    completed=0,
    expired=0,
    uncertain=0,
    oldest_seconds=0,
)


def test_alert_boundaries_and_redaction() -> None:
    assert alerts({"workers": 0}) == ["HEALTH_UNKNOWN", "NO_LIVE_WORKER"]
    for bad in (None, -1, True, "secret", 2**63):
        assert alerts({"workers": 1, "health": dict(EMPTY, failed=bad)}) == [
            "HEALTH_UNKNOWN"
        ]
    status = dict(
        active=True,
        workers=1,
        health=dict(EMPTY, queued=1, oldest_seconds=299, private="secret"),
        raw="secret",
    )
    assert alerts(status) == []
    assert "secret" not in json.dumps(report(status))
    assert alerts(dict(status, health=dict(EMPTY, queued=1, oldest_seconds=300))) == [
        "QUEUE_STALLED"
    ]


def test_dedicated_grant_and_status_scope(owner: Database) -> None:
    publisher = replace(owner, user="publisher")
    reviewer = replace(owner, user="reviewer")
    assert publisher.call("production_login", WS, "operator")
    assert reviewer.call("production_login", WS, "approver")
    assert not publisher.call("production_login", WS, "approver")
    assert not publisher.call("production_login", "another", "operator")
    for login in ("sender", "runner"):
        db = replace(owner, user=login)
        assert "health" not in control(db, FIRST, health=True)
        assert not db.call("production_login", WS, "submitter")
    owner.grant("publisher", "another", "submitter")
    assert not publisher.call("production_login", WS, "operator")
    install(owner, WS)
    assert control(reviewer, FIRST, health=True)["health"] == EMPTY
    with pytest.raises(DurableError, match="FORBIDDEN"):
        replace(owner, user="watcher").call("production_login", WS, "operator")


def test_health_transitions(
    owner: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    doc = FIRST.document
    doc["policy"]["tenant"] = "studio"
    path = tmp_path / "private-manifest"
    path.write_text(
        json.dumps(
            dict(
                schema=1,
                tenant="factory",
                workspace=WS,
                deployments=[
                    dict(
                        version="r1", implementation=FIRST.implementation, document=doc
                    )
                ],
            )
        )
    )
    path.chmod(0o600)
    monkeypatch.setenv("MAPLE_PG_USER", "watcher")
    monkeypatch.setenv("MAPLE_PG_DATABASE", owner.database)
    monkeypatch.setenv("MAPLE_PG_SOCKET", str(owner.unix_sock))
    monkeypatch.delenv("MAPLE_PG_HOST", raising=False)

    def poll(code: int) -> dict[str, Any]:
        assert main(["--manifest", str(path), FIRST.capability]) == code
        output = capsys.readouterr()
        assert "private" not in output.out + output.err
        return dict(json.loads(output.out))

    publisher = replace(owner, user="publisher")
    reviewer = replace(owner, user="reviewer")
    sender = replace(owner, user="sender")
    worker = replace(owner, user="runner")
    plan = FIRST.plan
    registry = Registry(worker, WS)
    assert poll(1)["alerts"] == ["NO_LIVE_WORKER"]
    token = registry.register("live", [FIRST.capability])
    control(publisher, FIRST, "propose", 0)
    control(reviewer, FIRST, "approve", 1)
    assert poll(0) == dict(active=True, alerts=[], health=EMPTY, workers=1)
    plan.submit(sender, "private-run", {"amount": 10000})
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_events SET recorded=recorded-interval '6 minutes' "
            "WHERE rid='private-run'"
        )
    assert poll(1)["alerts"] == ["QUEUE_STALLED"]
    assert control(publisher, SECOND, health=True)["health"] == EMPTY

    def fail(ctx: Any) -> dict[str, str]:
        raise RuntimeError("private failure")

    handlers = {
        "prepare": lambda ctx: {},
        "release": lambda ctx: {"receipt": "private"},
    }
    assert plan.step(worker, "private-run", "live", token, handlers) == "ready"
    assert poll(0)["health"]["queued"] == 1
    assert (
        plan.step(worker, "private-run", "live", token, handlers) == "awaiting_approval"
    )
    assert poll(1)["alerts"] == ["APPROVAL_WAITING"]
    plan.approve(
        reviewer, "private-run", plan.status(reviewer, "private-run")["request_id"]
    )
    assert plan.step(worker, "private-run", "live", token, handlers) == "completed"
    for rid, node in [("failed", "prepare"), ("uncertain", "release")]:
        plan.submit(sender, rid, {"amount": 9})
        if node == "release":
            plan.step(worker, rid, "live", token, handlers)
        plan.step(worker, rid, "live", token, {**handlers, node: fail})
    assert poll(1)["alerts"] == ["RECONCILIATION_REQUIRED", "RUN_FAILED"]
    plan.resolve(publisher, "uncertain", "private-evidence")
    plan.submit(sender, "lease", {"amount": 5})
    plan._call(worker, "lease", "claim", agent="live", token=token, ttl=120)
    assert poll(1)["health"] == dict(EMPTY, running=1, failed=1, completed=1)
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET expires=clock_timestamp() WHERE rid='lease'"
        )
    registry.withdraw("live", token)
    alarm = poll(1)
    assert alarm["alerts"] == ["NO_LIVE_WORKER", "LEASE_EXPIRED", "RUN_FAILED"]
    assert alarm["health"] == dict(EMPTY, expired=1, failed=1, completed=1)
    path.chmod(0o644)
    assert poll(2) == {"alerts": ["HEALTH_UNKNOWN"]}
