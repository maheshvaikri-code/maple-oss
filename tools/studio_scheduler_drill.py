"""Exercise a replicated scheduler in fresh Unix-only PostgreSQL 17 clusters."""

from __future__ import annotations

import secrets
import tempfile
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep

from maple.durable import Database, DurableError, DurableWorker
from tools._studio_pg_scheduler import PgLedger
from tools._studio_placement import advance, initial
from tools.durable_replication_drill import _require_sync, _scalar, _seed
from tools.durable_restore_drill import _PLAN, _client, _command, _server
from tools.studio_scheduler import run_agents


def _caught_up(peer: Database, lsn: str) -> None:
    deadline = monotonic() + 10
    while monotonic() < deadline:
        with peer._transaction() as cur:
            cur.execute(
                "SELECT pg_is_in_recovery() AND pg_last_wal_replay_lsn()>=%s::pg_lsn",
                (lsn,),
            )
            if cur.fetchone()[0]:
                return
        sleep(0.05)
    raise RuntimeError("Standby did not replay the reservation")


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="maple-schedule-", dir="/tmp"))
    print(f"Private drill retained at {root}", flush=True)
    primary, standby = root / "primary", root / "standby"
    _seed(primary, standby)
    host = dict(tenant="demo", skill="square", slots=1)
    policy = dict(hosts=dict(east=host, west=host), quotas=dict(demo=1), attempts=2)
    jobs = [
        dict(id=f"task{i}", tenant="demo", skill="square", value=i) for i in range(3)
    ]
    wave = advance(initial(policy, jobs), ["east"], {})
    with _server(primary) as source, _server(standby) as peer:
        _require_sync(source)
        old = PgLedger(source, "demo", "lab")
        old.install()
        owner = secrets.token_hex(16)
        epoch = old.acquire(owner, 2)
        rev = old.write(owner, epoch, 0, wave)
        old.command("author", "a" * 32, dict(op="pool_request", version=0))
        old.command("reviewer", "b" * 32, dict(op="pool_reject", version=1))
        receipt = _client(source).submit("schedule", "echo", "1", jobs, _PLAN)
        _require_sync(source)
        lsn = _scalar(source, "SELECT pg_current_wal_flush_lsn()::text")
        _caught_up(peer, lsn)
        print("Synchronous standby replayed the schedule and workflow receipt")
        _command("pg_ctl", "-D", str(primary), "-w", "-m", "immediate", "stop")
        if (primary / "postmaster.pid").exists():
            raise RuntimeError("Old writer still registered")
        try:
            old.read()
        except DurableError as exc:
            if exc.code not in {"UNSAFE_SOCKET", "DATABASE_UNAVAILABLE"}:
                raise
        else:
            raise RuntimeError("Old writer still reachable")
        _caught_up(peer, lsn)
        _command("pg_ctl", "-D", str(standby), "-w", "promote")
        current = PgLedger(peer, "demo", "lab")
        if current.read() != (rev, wave) or current.report()["version"] != 2:
            raise RuntimeError("Scheduler recovery mismatch")
        client = _client(peer)
        if (
            client.submit("schedule", "echo", "1", jobs, _PLAN)["run_id"]
            != receipt["run_id"]
        ):
            raise RuntimeError("Workflow receipt mismatch")

        def handle(payload: list[dict], prior: dict, key: str) -> dict:
            return run_agents(current, policy, payload, standby=True)

        with DurableWorker(
            replace(peer, user="runner"),
            "lab",
            "controller",
            "echo",
            "1",
            {"echo": handle},
        ) as worker:
            if not worker.run_once() or worker.run_once():
                raise RuntimeError("Expected one workflow step")
        report = client.result(receipt["run_id"])["echo"]
        _, saved = current.read()
        if (
            not saved
            or report["done"] != 3
            or saved["quarantine"] != ["east"]
            or [j["attempt"] for j in saved["jobs"]] != [2, 1, 1]
        ):
            raise RuntimeError("Unexpected retry history")
        try:
            current.authorize(owner, epoch, rev)
        except RuntimeError as exc:
            if "stale epoch" not in str(exc):
                raise
        else:
            raise RuntimeError("Previous controller could still dispatch")
        print("Old writer offline, old controller fenced, receipt preserved")
        print(report)


if __name__ == "__main__":
    main()
