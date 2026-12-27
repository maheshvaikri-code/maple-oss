"""Run a synthetic pool batch as a durable MAPLE workflow step."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from maple.durable.client import DurableClient
from maple.durable.db import Database
from maple.durable.worker import DurableWorker
from tools._studio_leases import Ledger
from tools.studio_orchestration import supervise

pytestmark = pytest.mark.durable


def test_pool_step(durable_db: Database, tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    db = durable_db
    workspace = "pool-" + uuid4().hex
    db.grant(db.user, workspace, "submitter")
    db.grant(db.user, workspace, "worker", "batch@1")
    client = DurableClient(db, workspace)
    steps = [[dict(name="schedule", policy="pure")]]
    db.define(workspace, "batch", "1", steps)
    jobs = [
        dict(id="job" + str(n), skill="square", tenant="demo", value=n)
        for n in range(5)
    ]
    rid = client.submit("demo", "batch", "1", jobs, steps)["run_id"]

    def schedule(payload: list[dict], prior: dict, key: str) -> dict:
        policy = dict(
            hosts=dict(local=dict(skill="square", tenant="demo", slots=2)),
            quotas=dict(demo=2),
            attempts=1,
        )
        return supervise(Ledger(tmp_path / "state.db"), policy, payload, ["local"])

    with DurableWorker(
        db, workspace, "controller", "batch", "1", {"schedule": schedule}
    ) as worker:
        assert worker.run_once()
        assert not worker.run_once()
    assert client.result(rid)["schedule"]["done"] == 5
