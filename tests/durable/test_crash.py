"""Crash a real worker between the provider's commit and MAPLE's acknowledgement."""

from __future__ import annotations

import multiprocessing
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

if TYPE_CHECKING:
    from maple.durable.db import Database

pytestmark = pytest.mark.durable
_CRASH_AFTER_COMMIT = 86


def _crash_worker(ledger: Path, opaque: bool, workflow: str) -> None:
    from examples.durable_ticket import post_update
    from maple.durable.db import Database
    from maple.durable.worker import DurableWorker

    def ticket(payload: dict, prior: dict, effect_key: str) -> int:
        post_update(ledger, effect_key, payload["category"], opaque)
        os._exit(_CRASH_AFTER_COMMIT)

    with DurableWorker(
        Database.from_env(),
        "lab",
        f"first-{uuid4().hex}",
        workflow,
        "1",
        {"ticket": ticket},
        lease_seconds=1,
    ) as worker:
        worker.run_once()


def test_service_deduplicates_only_keyed_updates(tmp_path: Path) -> None:
    from examples.durable_ticket import post_update

    ledger = tmp_path / "service.sqlite"
    assert post_update(ledger, "key", "access", opaque=False) == 1
    assert post_update(ledger, "key", "access", opaque=False) == 1
    with pytest.raises(ValueError, match="different category"):
        post_update(ledger, "key", "general", opaque=False)
    assert post_update(ledger, "key", "access", opaque=True) == 2
    assert post_update(ledger, "key", "access", opaque=True) == 3


@pytest.mark.parametrize("policy", ["keyed", "opaque"])
def test_crash_after_commit_recovers_without_duplicate_update(
    durable_db: Database, tmp_path: Path, policy: str
) -> None:
    from examples.durable_ticket import post_update
    from maple.durable.client import DurableClient
    from maple.durable.worker import DurableWorker

    ledger = tmp_path / "service.sqlite"
    client = DurableClient(durable_db, "lab")
    workflow = f"crash-{uuid4().hex}"
    steps = [[{"name": "ticket", "policy": policy}]]
    durable_db.grant(durable_db.user, "lab", "worker", f"{workflow}@1")
    durable_db.define("lab", workflow, "1", steps)
    run_id = client.submit(
        f"crash-{uuid4().hex}",
        workflow,
        "1",
        {"category": "access"},
        steps,
    )["run_id"]
    opaque = policy == "opaque"
    child = multiprocessing.get_context("spawn").Process(
        target=_crash_worker, args=(ledger, opaque, workflow)
    )
    child.start()
    try:
        child.join(timeout=15)
        assert child.exitcode == _CRASH_AFTER_COMMIT
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=5)
        child.close()

    assert client.status(run_id)["state"] == "running"
    with closing(sqlite3.connect(ledger)) as sink:
        [(key,)] = sink.execute("SELECT effect_key FROM calls")
        assert key
        original = sink.execute("SELECT id, category FROM updates").fetchall()
        assert original == [(1, "access")]

        def ticket(payload: dict, prior: dict, effect_key: str) -> int:
            return post_update(ledger, effect_key, payload["category"], opaque)

        expected = "needs_reconciliation" if opaque else "succeeded"
        with DurableWorker(
            durable_db, "lab", f"next-{uuid4().hex}", workflow, "1", {"ticket": ticket}
        ) as worker:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                worker.run_once()
                if client.status(run_id)["state"] == expected:
                    break
                time.sleep(0.05)
            assert client.status(run_id)["state"] == expected
            worker.run_once()

        calls = sink.execute("SELECT effect_key FROM calls").fetchall()
        assert calls == [(key,)] * (1 if opaque else 2)
        assert sink.execute("SELECT id, category FROM updates").fetchall() == original


def _exit_at_boundary(ws, ledger, boundary):
    from examples.durable_ticket import post_update
    from maple.durable import Database, DurableWorker

    def ticket(payload, prior, key):
        if boundary == "after_intent":
            os._exit(87)
        return post_update(ledger, key, "access", False)

    with DurableWorker(
        Database.from_env(), ws, "early", "ticket", "1", {"post": ticket}
    ) as worker:
        if boundary == "before_intent":
            os._exit(87)
        if worker.run_once():
            os._exit(87)


@pytest.mark.parametrize(
    "boundary", ["before_intent", "after_intent", "after_completion"]
)
def test_restart_at_transaction_boundary(durable_db, tmp_path, boundary):
    from examples.durable_ticket import post_update
    from maple.durable import DurableClient, DurableWorker

    ws = "boundary_" + uuid4().hex
    ledger = tmp_path / "service.sqlite"
    db = durable_db
    db.grant(db.user, ws, "submitter")
    db.grant(db.user, ws, "worker", "ticket@1")
    client = DurableClient(db, ws)
    steps = [[{"name": "post", "policy": "keyed"}]]
    db.define(ws, "ticket", "1", steps)
    rid = client.submit("once", "ticket", "1", {}, steps)["run_id"]
    child = multiprocessing.get_context("spawn").Process(
        target=_exit_at_boundary, args=(ws, ledger, boundary)
    )
    child.start()
    try:
        child.join(timeout=15)
        assert child.exitcode == 87
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=5)
        child.close()
    assert (
        client.status(rid)["state"]
        == {
            "before_intent": "queued",
            "after_intent": "running",
            "after_completion": "succeeded",
        }[boundary]
    )
    if boundary == "after_intent":
        with db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.tasks SET lease_until=now() WHERE run_id=%s", (rid,)
            )

    def recover(payload, prior, key):
        return post_update(ledger, key, "access", False)

    with DurableWorker(
        db, ws, "replacement", "ticket", "1", {"post": recover}
    ) as worker:
        assert worker.run_once() == (boundary != "after_completion")
    assert client.result(rid) == {"post": 1}
    with closing(sqlite3.connect(ledger)) as sink:
        assert sink.execute("SELECT count(*) FROM calls").fetchone() == (1,)
