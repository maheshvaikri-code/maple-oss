"""Recover an actual guarded approval from a verified cold PostgreSQL copy."""

from __future__ import annotations

import os
import shutil
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Timer

import pytest

from maple.autonomy.workflow import WorkflowContext
from maple.designer.studio import Studio
from maple.durable.coordination import install_coordination
from maple.durable.evidence import compare
from maple.durable.exchange import install_exchange
from maple.durable.graph_runtime import (
    Deployment,
    grant_observer,
    install_dispatch,
    serve,
)
from maple.durable.registry import Registry
from maple.durable.succession import install_succession
from tests.durable.test_guard_processes import _plan
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import _cluster
from tools.durable_restore_drill import (
    _manifest,
    _pin_workspace,
    _server,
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


@pytest.mark.durable
def test_registered_designer_release_after_database_restart() -> None:
    if os.environ.get("MAPLE_GRAPH_RESTORE") != "1":
        pytest.skip("opt in to a private PostgreSQL restart")
    with TemporaryDirectory(prefix="restart-", dir="/tmp") as folder:
        path = Path(folder)
        editor = Studio(path / "design.db")
        document = _invoice().document
        document["policy"]["tenant"] = "studio"
        editor.request("editor", dict(op="save", document=document, base=0))
        saved = editor.request("auditor", dict(op="get", version=1))["document"]
        deployment = Deployment(saved, "lab", "r1", "invoice-build-17")
        plan = deployment.plan
        calls = []

        def prepare(context: WorkflowContext) -> dict[str, str]:
            calls.append("prepare")
            return {}

        def release(context: WorkflowContext) -> dict[str, str]:
            assert context.state["amount"] == 12500
            calls.append("release")
            return {"receipt": "synthetic"}

        handlers = {"prepare": prepare, "release": release}
        with ExitStack() as stack:
            owner = _cluster(path / "db", stack)
            owner.install()
            install_dispatch(owner)
            deployment.define(owner)
            with owner._transaction() as cur:
                for user in ("sender", "runner", "approver", "observer"):
                    cur.execute(f'CREATE ROLE "{user}" LOGIN')
            owner.grant("sender", "lab", "submitter")
            owner.grant("runner", "lab", "worker", plan.cap)
            owner.grant("approver", "lab", "approver")
            grant_observer(owner, "observer", deployment)
            sender = replace(owner, user="sender")
            plan.submit(sender, "trial", {"amount": 12500})
            stop = Event()
            timer = Timer(10, stop.set)
            timer.start()
            try:
                assert (
                    serve(
                        replace(owner, user="runner"),
                        deployment,
                        "before",
                        handlers,
                        stop,
                        max_steps=2,
                    )
                    == 2
                )
            finally:
                timer.cancel()
            pending = plan.status(sender, "trial")
            assert pending["state"] == "awaiting_approval"
        with _server(path / "db") as restored:
            plan.approve(
                replace(restored, user="approver"), "trial", pending["request_id"]
            )
            stop = Event()
            timer = Timer(10, stop.set)
            timer.start()
            try:
                assert (
                    serve(
                        replace(restored, user="runner"),
                        deployment,
                        "after",
                        handlers,
                        stop,
                        max_steps=1,
                    )
                    == 1
                )
            finally:
                timer.cancel()
            progress = replace(restored, user="observer").call(
                "graph_progress", "lab", plan.cap, plan.fingerprint, "trial"
            )
            assert progress["state"] == "completed"
            assert sum(e["event"] == "consume" for e in progress["events"]) == 1
            assert "12500" not in str(progress) and "synthetic" not in str(progress)
            assert calls == ["prepare", "release"]
