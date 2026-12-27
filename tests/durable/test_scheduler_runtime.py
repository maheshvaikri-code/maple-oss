"""Exercise managed admission during dispatch on a private database."""

from __future__ import annotations

from contextlib import closing
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable import Database
from tools._studio_pg_scheduler import PgLedger
from tools.studio_orchestration import supervise
from tools.studio_scheduler import run_agents

pytestmark = pytest.mark.durable
HOST = dict(tenant="demo", skill="square", slots=1)
POLICY = dict(hosts=dict(east=HOST, west=HOST), quotas=dict(demo=1), attempts=2)
JOBS = [dict(id=f"task{n}", tenant="demo", skill="square", value=n) for n in range(3)]


@pytest.fixture
def scheduler(durable_db: Database) -> PgLedger:
    name = "orchestration_" + uuid4().hex
    with closing(durable_db.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    ledger = PgLedger(replace(durable_db, database=name), "demo", "lab")
    ledger.install()
    return ledger


def toggle(ledger: PgLedger) -> None:
    version = ledger.report()["version"]
    ledger.command("author", "a" * 32, dict(op="pool_request", version=version))
    ledger.command("reviewer", "b" * 32, dict(op="pool_approve", version=version + 1))


def test_pause_between_waves(scheduler: PgLedger) -> None:
    def execute(host: str, skill: str, value: int) -> bool:
        assert value == 0
        toggle(scheduler)
        return True

    report = supervise(scheduler, POLICY, JOBS, ["east"], execute)
    assert report["done"] == 1 and report["queued"] == 2
    assert report["quarantined"] == 0 and report["running"] == 0
    _, state = scheduler.read()
    assert state and [j["attempt"] for j in state["jobs"]] == [1, 0, 0]


def test_pause_before_admission(
    scheduler: PgLedger, monkeypatch: pytest.MonkeyPatch
) -> None:
    check = scheduler.authorize

    def block(owner: str, epoch: int, revision: int) -> None:
        toggle(scheduler)
        check(owner, epoch, revision)

    monkeypatch.setattr(scheduler, "authorize", block)
    report = supervise(
        scheduler, POLICY, JOBS, ["east"], lambda *_: pytest.fail("executed")
    )
    assert report["queued"] == 3 and report["quarantined"] == 0
    assert scheduler.report()["paused"]
    _, state = scheduler.read()
    assert state and all(j["attempt"] == 0 for j in state["jobs"])


def test_agent_worker_failure(scheduler: PgLedger) -> None:
    calls = []

    def worker(host: str, skill: str, value: int) -> bool:
        calls.append((host, value))
        return host == "west"

    report = run_agents(scheduler, POLICY, JOBS, worker)
    assert report["done"] == 3 and report["quarantined"] == 1
    assert calls == [("east", 0), ("west", 0), ("west", 1), ("west", 2)]


def test_paused_batch(scheduler: PgLedger) -> None:
    toggle(scheduler)
    report = run_agents(scheduler, POLICY, JOBS, lambda *_: pytest.fail("executed"))
    assert report["queued"] == 3 and report["running"] == 0


def test_single_flight_channels(scheduler: PgLedger) -> None:
    with pytest.raises(ValueError):
        run_agents(scheduler, dict(POLICY, hosts=dict(east=dict(HOST, slots=2))), JOBS)
    assert scheduler.read() == (0, None)
