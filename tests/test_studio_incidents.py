"""Incident evidence against an isolated, column-restricted observer."""

from __future__ import annotations

import os
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError
from maple.observe import Event, Ledger
from tests._studio_campaign import seed_campaign
from tests.studio_lab import TENANT, WORKSPACE, _cluster, prepare
from tools._studio_data import StudioData
from tools._studio_incidents import incidents


def test_only_scoped_requests() -> None:
    source = Mock(spec=StudioData)
    body: object
    for body in (
        [],
        None,
        {"workspace": WORKSPACE},
        {"id": None},
        {"id": "bad"},
        {"id": str(uuid4()), "tenant": TENANT},
        {"id": "ABCDEFAB-1234-4321-ABCD-ABCDEFABCDEF"},
    ):
        with pytest.raises(ValueError):
            incidents(source, body)
    assert not source.mock_calls


def _snapshot(owner: Database) -> list[object]:
    with owner._transaction() as cur:
        cur.execute("""
            SELECT run_id,state,revision FROM maple_v1.runs
            UNION ALL SELECT task_id,state,generation FROM maple_v1.tasks
            UNION ALL SELECT run_id,kind,revision FROM maple_v1.events
            ORDER BY 1,2,3
        """)
        return list(cur.fetchall())


@pytest.mark.durable
@pytest.mark.skipif(
    os.environ.get("MAPLE_TEST_POSTGRES") != "1",
    reason="requires local PostgreSQL binaries",
)
def test_scoped_read_only_incidents(monkeypatch: pytest.MonkeyPatch) -> None:
    with TemporaryDirectory(prefix="inc-") as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        runtime = prepare(owner, stack, workflow_review=True)
        db = replace(runtime, user=owner.user)
        source = StudioData(
            tenant=TENANT,
            workspace=WORKSPACE,
            operator=replace(owner, user="author"),
            reporting=replace(owner, user="reporter"),
            runtime=runtime,
            role="author",
        )
        stack.callback(source.close)
        before = _snapshot(db)
        report = incidents(source, {})
        assert report and not report["more"]
        uncertain, approval = report["runs"]
        assert uncertain["state"] == "needs_reconciliation"
        assert approval["state"] == "awaiting_approval"
        assert "approver" in approval["guidance"]
        key = {"id": uncertain["id"]}
        detail = incidents(source, key)
        assert detail and "Do not retry" in detail["guidance"]
        assert detail["observed"] is None and detail["case"] is None
        assert detail["tasks"] == [
            dict(
                name="notify",
                state="uncertain",
                stage=0,
                agent="Elm",
                generation=1,
                node=None,
            )
        ]
        assert "test-only-secret" not in str(detail)
        pins = {
            (WORKSPACE, "supplier-notice", "2", "notify"): "wrong",
            ("outside", "supplier-notice", "1", "notify"): "private",
        }
        monkeypatch.setattr(source, "lab_nodes", pins, raising=False)
        assert incidents(source, key) == detail
        pins[WORKSPACE, "supplier-notice", "1", "notify"] = "notice-gateway"
        linked = incidents(source, key)
        assert linked and linked["tasks"][0]["node"] == "notice-gateway"
        pins[WORKSPACE, "supplier-notice", "1", "notify"] = "invalid/name"
        with pytest.raises(ValueError, match="configured node"):
            incidents(source, key)
        # Simulate the event reader returning the previous revision.
        stale = dict(detail, events=detail["events"][:-1])
        with patch("tools._studio_incidents.investigate", return_value=stale):
            with pytest.raises(ValueError, match="changed"):
                incidents(source, key)
        assert incidents(source, {"id": str(uuid4())}) is None
        with monkeypatch.context() as scope:
            scope.setattr(source, "_workspace", "outside")
            assert incidents(source, key) is None
            assert incidents(source, {}) == {
                "workspace": "outside",
                "runs": [],
                "more": False,
            }
        for attr, value in (("_tenant", "outside"), ("role", "reviewer")):
            with monkeypatch.context() as scope:
                scope.setattr(source, attr, value)
                for body in ({}, key):
                    with pytest.raises(DurableError):
                        incidents(source, body)
        assert before == _snapshot(db)

        campaign = seed_campaign(db, TENANT, WORKSPACE, Path(tmp))
        monkeypatch.setattr(source, "lab_campaign", campaign, raising=False)
        case = campaign.report(TENANT, WORKSPACE)["cases"][-1]
        ledger = Ledger(Path(tmp) / "observe.db", TENANT, capacity=10)
        ledger.append(
            [
                Event(
                    TENANT,
                    "fixture",
                    workflow,
                    case["id"],
                    100,
                    "workflow",
                    "ok",
                    case["worker"],
                    workflow=workflow,
                )
                for workflow in ("evaluation", "other")
            ]
        )
        monkeypatch.setattr(source, "_ledger", ledger)
        result = incidents(source, {"id": case["id"]})
        assert result and result["case"] == case and not case["passed"]
        assert len(result["observed"]["events"]) == 1
        with db._transaction() as cur:
            cur.execute(
                """
                INSERT INTO maple_v1.runs(workspace,principal,submission_key,workflow,version,payload,state)
                SELECT %s,'private',i::text,'supplier-screening','1','{}','failed'
                FROM generate_series(1,51) i
            """,
                (WORKSPACE,),
            )
        report = incidents(source, {})
        assert report and report["more"] and len(report["runs"]) == 52
        assert "private" not in str(report)
