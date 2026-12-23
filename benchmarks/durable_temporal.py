"""Optional local ticket comparator. See docs/qa/durable-temporal.md.

Requires a dedicated Python environment with the Temporal SDK, a verified
Temporal CLI and PostgreSQL 17 tools. No project dependency is changed.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import timedelta
from multiprocessing import get_context
from multiprocessing.synchronize import Event
from pathlib import Path
from time import monotonic, sleep
from typing import Any, Iterator
from uuid import uuid4

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from examples.durable_ticket import _classify, post_update

_PAYLOAD = {"subject": "Test login issue"}
_CRASH = 86
_TIMEOUT = 20


@workflow.defn
class Ticket:
    """One deterministic classification, one approval, one keyed activity."""

    def __init__(self) -> None:
        self.category = ""
        self.approved = False

    @workflow.query
    def pending(self) -> str:
        return self.category

    @workflow.signal
    def approve(self) -> None:
        self.approved = True

    @workflow.run
    async def run(self, payload: dict[str, str]) -> int:
        self.category = _classify(payload, {}, "")
        await workflow.wait_condition(lambda: self.approved)
        result = await workflow.execute_activity(
            "post",
            self.category,
            activity_id="post",
            task_queue="updates",
            result_type=int,
            start_to_close_timeout=timedelta(seconds=1),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(milliseconds=1), maximum_attempts=3
            ),
        )
        if not isinstance(result, int):
            raise ValueError("invalid provider result")
        return result


def _child(engine: str, endpoint: str, ledger: Path, crash: bool, done: Event) -> None:
    def post(category: str, key: str) -> int:
        result = post_update(ledger, key, category, False)
        if crash:
            os._exit(_CRASH)
        return result

    if engine == "maple":
        from maple.durable import Database, DurableWorker

        def handler(payload: object, prior: dict[str, str], key: str) -> int:
            return post(prior["classify"], key)

        db = Database("runner", "postgres", unix_sock=endpoint)
        with DurableWorker(
            db, "lab", uuid4().hex, "ticket", "1", {"post": handler}, lease_seconds=1
        ) as worker:
            while not worker.run_once():
                sleep(0.02)
        return

    @activity.defn(name="post")
    async def submit(category: str) -> int:
        info = activity.info()
        return post(category, f"{info.workflow_run_id}/{info.activity_id}")

    async def serve() -> None:
        client = await Client.connect(endpoint)
        async with Worker(client, task_queue="updates", activities=[submit]):
            while not done.is_set():
                await asyncio.sleep(0.05)

    asyncio.run(serve())


@contextmanager
def _worker(engine: str, endpoint: str, ledger: Path, crash: bool) -> Iterator[None]:
    ctx = get_context("spawn")
    done = ctx.Event()
    child = ctx.Process(target=_child, args=(engine, endpoint, ledger, crash, done))
    child.start()
    try:
        yield
        if not crash:
            done.set()
        child.join(_TIMEOUT)
        if child.exitcode != (_CRASH if crash else 0):
            raise RuntimeError(f"unexpected {engine} worker exit {child.exitcode}")
    finally:
        if child.is_alive():
            child.kill()
            child.join(5)
        child.close()


def _audit(ledger: Path, calls: int) -> None:
    with closing(sqlite3.connect(ledger)) as db:
        rows = db.execute("SELECT id,category,effect_key FROM updates").fetchall()
        attempts = db.execute("SELECT effect_key FROM calls").fetchall()
    if len(rows) != 1 or rows[0][:2] != (1, "access") or not rows[0][2]:
        raise RuntimeError("unexpected provider update")
    if attempts != [(rows[0][2],)] * calls:
        raise RuntimeError("attempt count or effect key mismatch")


def _crash(engine: str, endpoint: str, ledger: Path) -> float:
    with _worker(engine, endpoint, ledger, True):
        pass
    start = monotonic()
    _audit(ledger, 1)
    return start


def _report(engine: str, ledger: Path, setup: float, start: float, result: int) -> None:
    elapsed = monotonic() - start
    if result != 1:
        raise RuntimeError("wrong returned update ID")
    _audit(ledger, 2)
    print(
        json.dumps(
            dict(
                engine=engine,
                setup_s=round(setup, 3),
                recovery_s=round(elapsed, 3),
                result=result,
                calls=2,
                updates=1,
            )
        ),
        flush=True,
    )


def _maple(root: Path) -> None:
    from maple.durable import DurableClient, DurableWorker
    from tools.durable_restore_drill import _client, _command, _server

    begin = monotonic()
    data, ledger = root / "postgres", root / "maple.sqlite"
    _command(
        "initdb",
        "-D",
        str(data),
        "-U",
        "owner",
        "--auth-local=trust",
        "--auth-host=reject",
        "-E",
        "UTF8",
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    if (data / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("PostgreSQL 17 required")
    with _server(data) as owner:
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
            cur.execute("CREATE ROLE reviewer LOGIN")
        owner.install()
        owner.grant("sender", "lab", "submitter")
        owner.grant("runner", "lab", "worker", "ticket@1")
        owner.grant("reviewer", "lab", "approver")
        plan: list[list[dict[str, Any]]] = [
            [{"name": "classify", "policy": "pure"}],
            [{"name": "post", "policy": "keyed", "approval": True}],
        ]
        owner.define("lab", "ticket", "1", plan)
        client = _client(owner)
        setup = monotonic() - begin
        rid = client.submit("demo", "ticket", "1", _PAYLOAD, plan)["run_id"]
        with DurableWorker(
            replace(owner, user="runner"),
            "lab",
            "a",
            "ticket",
            "1",
            {"classify": _classify},
        ) as worker:
            if not worker.run_once():
                raise RuntimeError("classification not dispatched")
        state = client.status(rid)
        if state["state"] != "awaiting_approval" or ledger.exists():
            raise RuntimeError("missing approval gate")
        reviewer = DurableClient(replace(owner, user="reviewer"), "lab")
        reviewer.approve(rid, state["revision"], "reviewed")
        endpoint = str(owner.unix_sock)
        start = _crash("maple", endpoint, ledger)
        with _worker("maple", endpoint, ledger, False):
            while client.status(rid)["state"] != "succeeded":
                if monotonic() - start > _TIMEOUT:
                    raise TimeoutError("MAPLE result")
                sleep(0.02)
            _report("maple", ledger, setup, start, client.result(rid)["post"])


async def _temporal(root: Path) -> None:
    executable = shutil.which("temporal")
    if not executable:
        raise RuntimeError("verified Temporal CLI required")
    begin = monotonic()
    ledger = root / "temporal.sqlite"
    async with await WorkflowEnvironment.start_local(
        ip="127.0.0.1",
        dev_server_existing_path=executable,
        dev_server_database_filename=str(root / "temporal.db"),
        dev_server_startup_timeout=timedelta(seconds=_TIMEOUT),
        ui=False,
    ) as env:
        endpoint = env.client.service_client.config.target_host
        if not endpoint.startswith("127.0.0.1:"):
            raise RuntimeError("loopback only")
        async with Worker(env.client, task_queue="tickets", workflows=[Ticket]):
            setup = monotonic() - begin
            handle = await env.client.start_workflow(
                Ticket.run, _PAYLOAD, id=uuid4().hex, task_queue="tickets"
            )
            if await handle.query(Ticket.pending) != "access" or ledger.exists():
                raise RuntimeError("missing approval gate")
            await handle.signal(Ticket.approve)
            start = await asyncio.to_thread(_crash, "temporal", endpoint, ledger)
            with _worker("temporal", endpoint, ledger, False):
                result = await asyncio.wait_for(handle.result(), timeout=_TIMEOUT)
                _report("temporal", ledger, setup, start, result)


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="maple-compare-", dir="/tmp"))
    print(f"private synthetic ledgers retained at {root}", flush=True)
    _maple(root)
    asyncio.run(asyncio.wait_for(_temporal(root), timeout=90))


if __name__ == "__main__":
    main()
