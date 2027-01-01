"""Loopback Studio and one independent worker on a disposable private cluster."""

from __future__ import annotations

import json
import multiprocessing
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from threading import Thread
from typing import Any

from maple.durable import Database, DurableError
from maple.durable.graph_runtime import (
    Deployment,
    grant_observer,
    install_dispatch,
    serve,
)
from tests.studio_lab import TENANT, WORKSPACE, _provision
from tools._studio_graph_runtime import attach
from tools.management_studio import StudioServer


def _invoice(workspace: str = WORKSPACE) -> Deployment:
    document = dict(
        graph=dict(
            version=1,
            name="invoice",
            entry="prepare",
            nodes=dict(
                prepare=dict(next="release"),
                release=dict(next="__end__", writes=["receipt"]),
            ),
            state=dict(amount="integer", receipt="string"),
            inputs=["amount"],
            required_stages=["node.enter"],
        ),
        positions=dict(prepare=[40, 80], release=[300, 80]),
        effects=["release"],
        policy=dict(
            schema=1,
            revision="r1",
            tenant="studio",
            stages=["node.enter"],
            rules=[
                dict(
                    id="threshold",
                    stage="node.enter",
                    target="release",
                    effect="require_approval",
                    when=dict(key="amount", op="gte", value=10000),
                )
            ],
        ),
    )
    return Deployment(document, workspace, "r1", "invoice-lab-v1")


def _worker(db: Database, stop: Any) -> None:
    serve(
        db,
        _invoice(),
        "invoice-worker",
        {"prepare": lambda ctx: {}, "release": lambda ctx: {"receipt": "lab-private"}},
        stop,
        interval=0.1,
    )


def _start(path: Path, stack: ExitStack) -> tuple[dict[str, StudioServer], Database]:
    owner, make_source = _provision(
        path, stack, TENANT, WORKSPACE, unified=False, workbench=False
    )
    db = replace(owner, database="workflows")
    item = _invoice()
    install_dispatch(db)
    item.define(db)
    with db._transaction() as cur:
        cur.execute("CREATE ROLE graph_author LOGIN")
        cur.execute("CREATE ROLE graph_reviewer LOGIN")
        cur.execute("CREATE ROLE graph_approver LOGIN")
        cur.execute("CREATE ROLE graph_worker LOGIN")
    db.grant("graph_author", WORKSPACE, "submitter")
    grant_observer(db, "graph_reviewer", item)
    db.grant("graph_approver", WORKSPACE, "approver")
    db.grant("graph_worker", WORKSPACE, "worker", item.capability)
    context = multiprocessing.get_context("spawn")
    stop = context.Event()
    worker = context.Process(
        target=_worker, args=(replace(db, user="graph_worker"), stop)
    )
    worker.start()

    def shutdown() -> None:
        stop.set()
        worker.join(12)
        if worker.is_alive():
            worker.kill()
            worker.join()
        if worker.exitcode:
            raise RuntimeError("Graph worker failed")

    stack.callback(shutdown)
    servers = {}
    for role in ("author", "reviewer"):
        source = make_source(role)
        server = stack.enter_context(StudioServer(source))
        attach(source, replace(db, user=f"graph_{role}"), [item])
        thread = Thread(target=server.serve_forever)
        thread.start()
        stack.callback(thread.join)
        stack.callback(server.shutdown)
        servers[role] = server
    return servers, db


def _approve(db: Database, run_id: str) -> None:
    plan = _invoice().plan
    login = replace(db, user="graph_approver")
    plan.approve(login, run_id, plan.status(login, run_id)["request_id"])


def main() -> None:
    """Emit local endpoints and accept an independent approve command on stdin."""
    with tempfile.TemporaryDirectory(prefix="graph-") as tmp, ExitStack() as stack:
        servers, db = _start(Path(tmp), stack)
        endpoints = {role: [s.origin, s.token] for role, s in servers.items()}
        print(json.dumps(endpoints), flush=True)
        for line in sys.stdin:
            if not line.strip():
                break
            command, _, run_id = line.strip().partition(" ")
            approved = False
            if command == "approve":
                try:
                    _approve(db, run_id)
                    approved = True
                except DurableError:
                    approved = False
            print(json.dumps({"approved": approved}), flush=True)


if __name__ == "__main__":
    main()
