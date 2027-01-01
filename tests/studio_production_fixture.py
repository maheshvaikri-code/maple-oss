"""Managed Studio and real production admission against a private test cluster."""

from __future__ import annotations

import json
import multiprocessing
import secrets
import sys
import tempfile
import time
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from threading import Thread
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP

from maple.agents import agent, simulated
from maple.durable import Database
from maple.durable.graph_runtime import install_dispatch
from maple.observe import Ledger
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import TENANT, WORKSPACE, _provision
from tools._production_bindings import Bindings
from tools._production_gate import control, grant_observer, install
from tools._production_manifest import load
from tools._production_service import worker
from tools._studio_auth import create_local
from tools._studio_data import StudioData
from tools._studio_graph_runtime import ReleaseDesk, attach_production
from tools._studio_identity import Identity
from tools.management_studio import StudioServer


def _run(db: Database, stop: Any, path: Path) -> None:
    assessor = agent(
        "assessor", model=simulated(lambda text: "redacted-fixture"), tenant=TENANT
    )
    bindings = Bindings(_invoice(), TENANT, "invoice-lab-v1", Ledger(path, TENANT))
    worker(
        db,
        _invoice(),
        "invoice-worker",
        {
            "prepare": lambda ctx: {},
            "release": bindings.agent("release", assessor, "amount", "receipt"),
        },
        stop,
        interval=0.1,
    )


def main() -> None:
    with tempfile.TemporaryDirectory(
        prefix="managed-workflow-"
    ) as tmp, ExitStack() as stack:
        path = Path(tmp)
        owner, source = _provision(
            path, stack, TENANT, WORKSPACE, unified=False, workbench=False
        )
        db = replace(owner, database="workflows")
        deploy = _invoice()
        document = deploy.document
        document["policy"]["tenant"] = "studio"
        manifest = path / "manifest.json"
        manifest.touch(mode=0o600)
        manifest.write_text(
            json.dumps(
                dict(
                    schema=1,
                    tenant=TENANT,
                    workspace=WORKSPACE,
                    deployments=[
                        dict(
                            version="r1",
                            implementation=deploy.implementation,
                            document=document,
                        )
                    ],
                )
            )
        )
        bundle = load(manifest)
        install_dispatch(db)
        install(db, WORKSPACE)
        deploy.define(db)
        with db._transaction() as cur:
            for role in ("author", "reviewer", "operator", "approver", "worker"):
                cur.execute(f"CREATE ROLE prod_{role} LOGIN")
        db.grant("prod_author", WORKSPACE, "submitter")
        db.grant("prod_worker", WORKSPACE, "worker", deploy.capability)
        db.grant("prod_operator", WORKSPACE, "operator")
        db.grant("prod_approver", WORKSPACE, "approver")
        grant_observer(db, "prod_reviewer", deploy)
        operator = replace(db, user="prod_operator")
        approver = replace(db, user="prod_approver")
        context = multiprocessing.get_context("spawn")
        stop = context.Event()
        process = context.Process(
            target=_run,
            args=(replace(db, user="prod_worker"), stop, path / "observe.db"),
        )
        process.start()

        def finish() -> None:
            stop.set()
            process.join(10)
            if process.is_alive():
                process.kill()
                process.join()
            if process.exitcode:
                raise RuntimeError("Worker exited unexpectedly")

        stack.callback(finish)
        deadline = time.monotonic() + 15
        while not control(operator, deploy)["ready"]:
            if time.monotonic() > deadline or not process.is_alive():
                raise RuntimeError("Worker registration timed out")
            time.sleep(0.1)
        sessions = {}
        codes = {}
        data: StudioData | ReleaseDesk
        for role in ("author", "reviewer", "operator", "approver"):
            login = replace(db, user="prod_" + role)
            if role in ("operator", "approver"):
                data = ReleaseDesk(login, bundle, role)
            else:
                data = source(role)
                attach_production(data, login, bundle)
            password = secrets.token_urlsafe(24)
            seed = secrets.token_bytes(20)
            codes[role] = TOTP(seed, 6, hashes.SHA1(), 30)
            identity = Identity(
                data,
                dict(
                    mode="local",
                    tenant=TENANT,
                    workspace=WORKSPACE,
                    role=role,
                    operator=data._operator.user,
                    settings=create_local(role, password, seed),
                ),
            )
            server = stack.enter_context(StudioServer(data, identity=identity))
            thread = Thread(target=server.serve_forever)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            sessions[role] = [server.origin, password]
        print(json.dumps(sessions), flush=True)
        for line in sys.stdin:
            command = line.strip()
            if not command:
                break
            if command in codes:
                print(
                    json.dumps({"code": codes[command].generate(time.time()).decode()}),
                    flush=True,
                )
                continue
            if command not in ("propose", "approve", "pause"):
                raise ValueError
            revision = control(operator, deploy)["revision"]
            result = control(
                approver if command == "approve" else operator,
                deploy,
                command,
                revision,
            )
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
