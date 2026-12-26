"""Bounded, synthetic, two-principal burst on the isolated test authority."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from math import ceil
from multiprocessing import get_context
from threading import Barrier, Event, local
from time import monotonic, sleep
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest

from maple.durable import Database, DurableClient, DurableError, Registry
from maple.durable.pool import run_pool

pytestmark = pytest.mark.durable
_USERS = ("maple_test_client", "maple_test_worker")
_RUNS = 40
_SECONDS = 60


def _serve(
    db: Database, workspace: str, pooled: bool, gate: Barrier, drain: Any, opens: Any
) -> None:
    connect = Database.connect
    slot = local()
    stop = Event()

    def counted(owner: Database) -> Any:
        connection = connect(owner)
        with opens.get_lock():
            opens.value += 1
        return connection

    def echo(payload: object, prior: object, key: str) -> list[object]:
        # Each run_pool thread must be executing its first call concurrently.
        if not getattr(slot, "started", False):
            slot.started = True
            gate.wait()
        return [os.getpid(), payload]

    with patch.object(Database, "connect", counted):
        # run_pool accepts a threading.Event. Bridge the parent's drain
        # signal without keeping a child alive if its pool fails early.
        with ThreadPoolExecutor(1) as executor:
            future = executor.submit(
                run_pool,
                db,
                workspace,
                db.user,
                "echo",
                "1",
                {"echo": echo},
                size=2,
                connection_limit=2 if pooled else None,
                stop=stop,
                idle_seconds=0.05,
            )
            try:
                while not future.done() and not drain.wait(0.05):
                    continue
            finally:
                stop.set()
            future.result()


def _burst(
    db: Database, workspace: str, pooled: bool, start: float
) -> tuple[float, dict[str, int], dict[str, int]]:
    ctx = get_context("spawn")
    gate = ctx.Barrier(4, timeout=_SECONDS)
    drain = ctx.Event()
    counters = {user: ctx.Value("i", 0) for user in _USERS}
    deadline = start + _SECONDS
    children = []
    pids = {}
    try:
        for user in _USERS:
            worker = replace(db, user=user)
            child = ctx.Process(
                target=_serve,
                args=(worker, workspace, pooled, gate, drain, counters[user]),
            )
            child.start()
            children.append(child)
            assert child.pid is not None
            pids[user] = child.pid
        assert len(set(pids.values())) == 2
        while True:
            assert all(child.exitcode is None for child in children)
            assert monotonic() < deadline, "burst timed out"
            with db._transaction() as cur:
                cur.execute(
                    """SELECT count(*) FROM maple_v1.runs
                       WHERE workspace=%s AND state='succeeded'""",
                    (workspace,),
                )
                if cur.fetchone()[0] == _RUNS:
                    break
            sleep(0.01)
        elapsed = monotonic() - start
        drain.set()
        for child in children:
            child.join(max(0, deadline - monotonic()))
            assert child.exitcode == 0
        assert monotonic() <= deadline
    finally:
        for child in children:
            if child.is_alive():
                child.kill()
                child.join(5)
            child.close()
    return elapsed, pids, {user: counter.value for user, counter in counters.items()}


def _audit(
    client: DurableClient, expected: dict[str, int], pids: dict[str, int]
) -> dict[str, float]:
    assert Registry(client.db, client.workspace).discover("echo@1") == []
    with client.db._transaction() as cur:
        cur.execute(
            """SELECT r.run_id, r.state, t.state, t.generation, t.agent_id,
                      c.principal, s.principal, t.output,
                      EXTRACT(epoch FROM s.occurred_at-a.occurred_at)::float8 * 1000
               FROM maple_v1.runs r
               LEFT JOIN maple_v1.tasks t ON t.run_id=r.run_id
               LEFT JOIN maple_v1.events a ON a.run_id=r.run_id AND a.kind='accepted'
               LEFT JOIN maple_v1.events c ON c.run_id=r.run_id AND c.kind='claimed'
               LEFT JOIN maple_v1.events s ON s.run_id=r.run_id AND s.kind='succeeded'
               WHERE r.workspace=%s""",
            (client.workspace,),
        )
        rows = cur.fetchall()
    # A repeated claim or terminal event would multiply rows in the join.
    assert len(rows) == len(expected) == _RUNS
    assert {row[0] for row in rows} == set(expected)
    slots = set()
    durations = []
    for rid, state, task, generation, agent, claim, finish, output, ms in rows:
        assert (state, task, generation) == ("succeeded", "completed", 1)
        assert claim == finish == agent.rsplit("-", 1)[0]
        assert output == [pids[claim], expected[rid]]
        assert ms >= 0
        slots.add(agent)
        durations.append(ms)
    assert slots == {f"{user}-{slot}" for user in _USERS for slot in (1, 2)}
    durations.sort()
    return {
        f"p{p}": round(durations[ceil(p * _RUNS / 100) - 1], 3) for p in (50, 95, 99)
    }


@pytest.mark.parametrize("pooled", [False, True], ids=["fresh", "pooled"])
def test_two_process_capacity(durable_db: Database, pooled: bool) -> None:
    workspace = f"burst-{uuid4().hex}"
    for user in _USERS:
        durable_db.grant(user, workspace, "worker", "echo@1")
    durable_db.grant(durable_db.user, workspace, "submitter")
    plan = [[{"name": "echo", "policy": "pure"}]]
    durable_db.define(workspace, "echo", "1", plan)
    client = DurableClient(durable_db, workspace)
    with durable_db._transaction() as cur:
        cur.execute("INSERT INTO maple_v1.capacity VALUES(%s,%s)", (workspace, _RUNS))

    start = monotonic()
    receipts = []
    for i in range(_RUNS):
        assert monotonic() - start < _SECONDS
        receipts.append(client.submit(str(i), "echo", "1", i, plan))
    with pytest.raises(DurableError, match="OVERLOADED"):
        client.submit("overflow", "echo", "1", _RUNS, plan)
    assert client.submit("0", "echo", "1", 0, plan) == receipts[0]

    elapsed, pids, opens = _burst(durable_db, workspace, pooled, start)
    expected = {receipt["run_id"]: i for i, receipt in enumerate(receipts)}
    latency = _audit(client, expected, pids)
    if pooled:
        assert all(1 <= count <= 2 for count in opens.values())
    else:
        assert sum(opens.values()) >= 3 * _RUNS  # claim, renew and finish
    summary = {
        "mode": "pooled" if pooled else "fresh",
        "runs": _RUNS,
        "elapsed_seconds": round(elapsed, 4),
        "runs_per_second": round(_RUNS / elapsed, 2),
        "accepted_to_succeeded_ms": latency,
        "connection_opens": opens,
    }
    print(json.dumps(summary, sort_keys=True))


@pytest.mark.parametrize("limit", [0, True, 33])
def test_public_pool_refuses_invalid_limit(limit: int) -> None:
    stop = Event()
    with pytest.raises(DurableError, match="INVALID_POOL"):
        run_pool(
            Database("worker", "lab"),
            "lab",
            "node",
            "echo",
            "1",
            {},
            size=1,
            stop=stop,
            connection_limit=limit,
        )
    assert stop.is_set()
