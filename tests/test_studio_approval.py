"""Real authorization and decision boundaries in a disposable local cluster."""

from __future__ import annotations

import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import replace
from unittest.mock import patch

import pytest

from maple.durable import Database, DurableClient, DurableError
from tests import test_studio_shared
from tests._studio_approval import LabReview
from tests.studio_lab import TENANT, WORKSPACE, main, prepare
from tools._studio_data import StudioData
from tools._studio_directory import Conflict

cluster = test_studio_shared.cluster

pytestmark = pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Studio integration requires POSIX and Python 3.11+",
)


@pytest.mark.parametrize(
    "other", ["--local", "--identity-test", "--directory", "--shared", "--native"]
)
def test_exclusive_lab_mode(other: str) -> None:
    with patch.object(
        sys, "argv", ["studio_lab.py", "--workflow-review", other]
    ), pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_disposable_workflow_review(cluster: Database) -> None:
    with ExitStack() as stack:
        runtime = prepare(cluster, stack, workflow_review=True)
        source = StudioData(
            tenant=TENANT,
            workspace=WORKSPACE,
            operator=replace(cluster, user="reviewer"),
            reporting=replace(cluster, user="reporter"),
            runtime=runtime,
            role="reviewer",
        )
        stack.callback(source.close)
        key = secrets.token_urlsafe(32)
        review = LabReview(source, key)
        runs = {run["state"]: run["id"] for run in source._activity()["runs"]}
        pending = runs["awaiting_approval"]
        uncertain = runs["needs_reconciliation"]
        sender = DurableClient(replace(runtime, user="sender"), WORKSPACE)
        before = sender.history(pending)
        blocked = sender.status(uncertain)

        with patch.object(source, "role", "author"), pytest.raises(
            DurableError, match="FORBIDDEN"
        ):
            review(dict(id=pending))
        with patch.object(
            source, "_operator", replace(cluster, user="author")
        ), pytest.raises(DurableError, match="FORBIDDEN"):
            review(dict(id=pending))
        with patch.object(source, "_tenant", "other"), pytest.raises(
            DurableError, match="POLICY_UNAVAILABLE"
        ):
            review(dict(id=pending))
        malformed: list[dict[str, object]] = [
            {},
            dict(id=[]),
            dict(id=pending, key=key),
            dict(id=pending, revision=2, key=key),
            dict(id=pending, revision="2", key=key, op="resolve"),
        ]
        for bad in malformed:
            with pytest.raises(ValueError):
                review(bad)
        assert review(dict(id=pending)) == dict(
            id=pending,
            workflow="purchase-release",
            version="1",
            revision="2",
            stage=0,
            tasks=["release"],
        )
        command = dict(id=pending, revision="2", key=key)
        with pytest.raises(DurableError, match="FORBIDDEN"):
            sender.approve(pending, 2, "Self approval refused")
        with pytest.raises(DurableError, match="FORBIDDEN"):
            DurableClient(runtime, WORKSPACE).approve(pending, 2, "Observer refused")
        with pytest.raises(Conflict):
            review(dict(command, revision="1"))
        with pytest.raises(Conflict):
            review(dict(command, id=uncertain, revision=str(blocked["revision"])))
        assert sender.status(uncertain) == blocked
        locked = LabReview(source, key)
        for wrong in ("", "🗝", secrets.token_urlsafe(32), "a" * 43, "b" * 43, key):
            with pytest.raises(DurableError, match="FORBIDDEN"):
                locked(dict(command, key=wrong))
        assert sender.history(pending) == before

        def decide(_: int) -> bool:
            try:
                return review(command) == {"approved": True}
            except Conflict:
                return False

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(decide, range(2))) == [False, True]
        with pytest.raises(Conflict):
            review(command)
        assert sender.status(pending)["state"] == "queued"
        events = sender.history(pending)
        assert len(events) == len(before) + 1
        assert events[-1]["principal"] == "workflow_reviewer"
        assert events[-1]["kind"] == "approve"
        with runtime._transaction() as cur:
            cur.execute(
                "SELECT revision,kind,occurred_at FROM maple_v1.events WHERE run_id=%s",
                (pending,),
            )
            assert len(cur.fetchall()) == len(events)
        with pytest.raises(
            DurableError, match="FORBIDDEN"
        ), runtime._transaction() as cur:
            cur.execute("SELECT reason FROM maple_v1.events")
