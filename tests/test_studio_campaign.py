"""Studio distributed campaign receipts and refusal checks."""

from __future__ import annotations

import os
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

import pytest

from maple.durable import Database
from tests._studio_campaign import seed_campaign
from tests.studio_lab import TENANT, WORKSPACE, prepare
from tests.test_studio_shared import cluster as cluster


@pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Disposable PostgreSQL lab needs POSIX and Python 3.11+",
)
@pytest.mark.durable
def test_campaign_rows_are_committed_and_scoped(
    cluster: Database, tmp_path: Path
) -> None:
    with ExitStack() as stack:
        observer = prepare(cluster, stack)
        db = replace(observer, user=cluster.user)
        campaign = seed_campaign(db, TENANT, WORKSPACE, tmp_path)
        report = campaign.report(TENANT, WORKSPACE)
        assert report["passed"] == 3 and report["failed"] == 1
        assert report["replayed"] == 0
        assert len({row["worker"] for row in report["cases"]}) == 2
        assert len({row["id"] for row in report["cases"]}) == 4
        with observer._transaction() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            for row in report["cases"]:
                assert set(row) == {"id", "name", "passed", "worker"}
                cur.execute(
                    "SELECT r.state, t.agent_id FROM maple_v1.runs r "
                    "JOIN maple_v1.tasks t USING(run_id) "
                    "WHERE r.workspace=%s AND r.run_id=%s",
                    (WORKSPACE, row["id"]),
                )
                assert tuple(cur.fetchone()) == ("succeeded", row["worker"])
        for scope in ((TENANT, "other"), ("other", WORKSPACE)):
            with pytest.raises(ValueError):
                campaign.report(*scope)
