"""Recover an actual guarded approval from a verified cold PostgreSQL copy."""

from __future__ import annotations

import os
import shutil
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from maple.autonomy.workflow import WorkflowContext
from maple.durable.coordination import install_coordination
from maple.durable.evidence import compare
from maple.durable.exchange import install_exchange
from maple.durable.registry import Registry
from maple.durable.succession import install_succession
from tests.durable.test_guard_processes import _plan
from tests.studio_lab import _cluster
from tools.durable_restore_drill import (
    _manifest,
    _pin_workspace,
    _verified_server,
)


@pytest.mark.durable
def test_approval_survives_verified_cold_restore() -> None:
    if os.environ.get("MAPLE_GRAPH_RESTORE") != "1":
        pytest.skip("opt in to a private PostgreSQL cold-copy drill")
    with TemporaryDirectory(prefix="graph-", dir="/tmp") as folder:
        root = Path(folder)
        source, backup = root / "db", root / "copy"
        reference = root / "inventory.json"
        plan = _plan("lab")
        with ExitStack() as stack:
            owner = _cluster(source, stack)
            owner.install()
            for install in (install_coordination, install_succession, install_exchange):
                install(owner)
            with owner._transaction() as cur:
                for user in ("sender", "runner", "approver"):
                    cur.execute(f'CREATE ROLE "{user}" LOGIN')
            owner.grant("sender", "lab", "submitter")
            owner.grant("runner", "lab", "worker", plan.cap)
            owner.grant("approver", "lab", "approver")
            owner.grant(owner.user, "lab", "operator")
            plan.define(owner)
            sender = replace(owner, user="sender")
            worker = replace(owner, user="runner")
            plan.submit(sender, "invoice", {"amount": 10000})
            token = Registry(worker, "lab").register("before", [plan.cap])
            assert (
                plan.step(worker, "invoice", "before", token, {"pay": lambda _: {}})
                == "awaiting_approval"
            )
            request = plan.status(sender, "invoice")["request_id"]
            pin = _pin_workspace(owner, reference)
        manifest = _manifest(source)
        shutil.copytree(source, backup)
        with _verified_server(backup, root / "restored", manifest) as restored:
            assert not compare(
                restored, "lab", reference.read_bytes(), expected_sha256=pin
            )
            approver = replace(restored, user="approver")
            assert plan.status(approver, "invoice")["request_id"] == request
            plan.approve(approver, "invoice", request)
            worker = replace(restored, user="runner")
            token = Registry(worker, "lab").register("after", [plan.cap])

            def pay(context: WorkflowContext) -> dict[str, str]:
                assert context.state["amount"] == 10000
                return {"receipt": "synthetic"}

            assert (
                plan.step(worker, "invoice", "after", token, {"pay": pay})
                == "completed"
            )
            result = plan.status(approver, "invoice")
            assert result["checkpoint"]["state"]["receipt"] == "synthetic"
            assert sum(e["event"] == "consume" for e in result["events"]) == 1
