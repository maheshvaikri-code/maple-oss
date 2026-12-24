"""Concurrent pool dispatch and replacement on an isolated PostgreSQL authority."""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import replace
from multiprocessing import get_context
from threading import Barrier, Event
from typing import Iterator
from uuid import uuid4

import pytest

from maple.durable import Database, DurableClient, Registry
from maple.durable.pool import run_pool

pytestmark = pytest.mark.durable
_TIMEOUT_SECONDS = 20


def _serve(db: Database, workspace: str, prefix: str, size: int, gate: Barrier) -> None:
    stop = Event()

    def echo(payload: object, prior: object, key: str) -> list[object]:
        # Hold every slot until the parent has inspected the live leases.
        gate.wait()
        gate.wait()
        stop.set()
        return [os.getpid(), payload]

    run_pool(
        db,
        workspace,
        prefix,
        "echo",
        "1",
        {"echo": echo},
        size=size,
        stop=stop,
        idle_seconds=0.05,
    )


@contextmanager
def _dispatch(
    client: DurableClient, users: dict[str, str], size: int
) -> Iterator[dict[str, int]]:
    ctx = get_context("spawn")
    gate = ctx.Barrier(len(users) * size + 1, timeout=_TIMEOUT_SECONDS)
    processes = []
    pids = {}
    try:
        for prefix, user in users.items():
            worker = replace(client.db, user=user)
            process = ctx.Process(
                target=_serve, args=(worker, client.workspace, prefix, size, gate)
            )
            process.start()
            processes.append(process)
            assert process.pid is not None
            pids[prefix] = process.pid
        gate.wait()
        yield pids
        gate.wait()
        for process in processes:
            process.join(_TIMEOUT_SECONDS)
            assert process.exitcode == 0
    finally:
        for process in processes:
            if process.is_alive():
                process.kill()
                process.join()
            process.close()
    assert Registry(client.db, client.workspace).discover("echo@1") == []


def test_concurrent_pools_leave_queued_work_for_replacement(
    durable_db: Database,
) -> None:
    workspace = f"pool-{uuid4().hex}"
    users = {"east": "maple_test_worker", "west": "maple_test_client"}
    for user in users.values():
        durable_db.grant(user, workspace, "worker", "echo@1")
    durable_db.grant(durable_db.user, workspace, "submitter")
    plan = [[{"name": "echo", "policy": "pure"}]]
    durable_db.define(workspace, "echo", "1", plan)
    client = DurableClient(durable_db, workspace)
    registry = Registry(durable_db, workspace)

    runs = [client.submit(str(i), "echo", "1", i, plan)["run_id"] for i in range(4)]
    with _dispatch(client, users, size=2) as pids:
        assert len(set(pids.values())) == 2
        expected = {f"{prefix}-{slot}" for prefix in users for slot in (1, 2)}
        assert {a["agent_id"] for a in registry.discover("echo@1")} == expected
        owners = {}
        for rid in runs:
            (task,) = client.status(rid)["tasks"]
            assert task["state"] == "leased"
            owner = task["agent_id"]
            prefix = owner.split("-")[0]
            assert client.history(rid)[-1]["principal"] == users[prefix]
            owners[rid] = owner
        assert set(owners.values()) == expected
        queued = client.submit("extra", "echo", "1", "extra", plan)["run_id"]
        before = client.status(queued)

    for i, rid in enumerate(runs):
        prefix = owners[rid].split("-")[0]
        assert client.result(rid) == {"echo": [pids[prefix], i]}
    assert before["state"] == "queued"
    assert client.status(queued) == before
    with _dispatch(client, {"new": users["east"]}, size=1) as replacement:
        assert client.status(queued)["tasks"][0]["agent_id"] == "new-1"
    assert client.result(queued) == {"echo": [replacement["new"], "extra"]}
