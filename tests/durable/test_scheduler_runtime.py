"""Exercise managed admission during dispatch on a private database."""

from __future__ import annotations

from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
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


def test_recovery_requires_same_worker_binding(
    scheduler: PgLedger, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io
    import json
    import sys

    from tools._studio_placement import advance, initial
    from tools._studio_workers import workers
    from tools.studio_scheduler import main

    tmp_path.chmod(0o700)
    addresses = {
        h: dict(user="worker", port=22, address=f"127.0.0.{i}")
        for i, h in enumerate(("east", "west"), 1)
    }
    for name, value in (
        ("identity", "unused"),
        ("hosts.json", json.dumps(addresses)),
        ("known_hosts", "east ssh-ed25519 key1\nwest ssh-ed25519 key2"),
    ):
        path = tmp_path / name
        path.touch(mode=0o600)
        path.write_text(value)
    with workers(tmp_path, list(addresses)) as remote:
        bound = scheduler.for_execution(remote.binding)
        owner = "a" * 32
        epoch = bound.acquire(owner, 60)
        running = advance(initial(POLICY, JOBS), ["east"], {})
        bound.write(owner, epoch, 0, running)
    with scheduler._db._transaction() as cur:
        cur.execute("UPDATE maple_scheduler.ledger SET expires=clock_timestamp()")
    monkeypatch.setattr(Database, "from_env", lambda: scheduler._db)

    def takeover(extra: list[str]) -> int:
        monkeypatch.setattr(
            sys,
            "argv",
            ["scheduler", "standby", "--tenant", "demo", "--workspace", "lab", *extra],
        )
        monkeypatch.setattr(
            sys,
            "stdin",
            io.TextIOWrapper(
                io.BytesIO(json.dumps(dict(policy=POLICY, jobs=JOBS)).encode())
            ),
        )
        return main()

    with patch("subprocess.Popen") as launch:
        assert takeover([]) == 2
        addresses["east"]["port"] = 23
        (tmp_path / "hosts.json").write_text(json.dumps(addresses))
        assert takeover(["--workers", str(tmp_path)]) == 2
        addresses["east"]["port"] = 22
        (tmp_path / "hosts.json").write_text(json.dumps(addresses))
        (tmp_path / "known_hosts").write_text(
            "east ssh-ed25519 changed\nwest ssh-ed25519 key2"
        )
        assert takeover(["--workers", str(tmp_path)]) == 2
        launch.assert_not_called()
    assert bound.read() == (1, running)
    assert bound.acquire("b" * 32, 1) == epoch + 1
