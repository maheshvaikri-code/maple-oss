"""Synchronous PostgreSQL 17 failover drill in a disposable Unix-only lab.

Run python -m tools.durable_replication_drill. No existing DSN is used.
Only the locally created primary is stopped. Never restart its old timeline.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep
from typing import Any

from maple.durable import Database, DurableError, DurableWorker, Registry

from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)


def _scalar(db: Database, query: str) -> Any:
    with db._transaction() as cur:
        cur.execute(query)
        return cur.fetchone()[0]


def _seed(primary: Path, standby: Path) -> None:
    _command(
        "initdb",
        "-D",
        str(primary),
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
        "-c",
        "wal_level=replica",
        "-c",
        "wal_keep_size=64MB",
    )
    if (primary / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("PostgreSQL 17 required")
    with _server(primary) as owner:
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
            cur.execute("CREATE ROLE replicator LOGIN REPLICATION")
        owner.install()
        owner.grant("sender", "lab", "submitter")
        owner.grant("runner", "lab", "worker", "echo@1")
        owner.define("lab", "echo", "1", _PLAN)
    # Cold seed before any admissions. Only the primary waits for a peer.
    shutil.copytree(primary, standby)
    with (standby / "postgresql.conf").open("a") as config:
        config.write(
            f"\nprimary_conninfo='host={primary} port=5432 user=replicator "
            "application_name=maple_peer connect_timeout=2'\n"
        )
    (standby / "standby.signal").touch()
    with (primary / "postgresql.conf").open("a") as config:
        config.write("\nsynchronous_standby_names='FIRST 1 (maple_peer)'\n")


def _require_sync(db: Database) -> None:
    deadline = monotonic() + 15
    while monotonic() < deadline:
        if _scalar(
            db,
            """
            SELECT current_setting('fsync')='on'
               AND current_setting('full_page_writes')='on'
               AND current_setting('synchronous_commit')='on'
               AND current_setting('listen_addresses')=''
               AND EXISTS (SELECT FROM pg_stat_replication
                  WHERE application_name='maple_peer' AND state='streaming'
                  AND sync_state='sync' AND flush_lsn IS NOT NULL)
        """,
        ):
            return
        sleep(0.1)
    raise RuntimeError("no synchronous streaming peer, aborting drill")


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="maple-replica-", dir="/tmp"))
    print(f"private replication lab retained at {root}", flush=True)
    primary, standby = root / "primary", root / "standby"
    ledger = root / "receipts.json"
    _seed(primary, standby)
    with _server(primary) as source, _server(standby) as peer:
        _require_sync(source)
        if not _scalar(peer, "SELECT pg_is_in_recovery()"):
            raise RuntimeError("standby must be read only")
        try:
            _client(peer).submit("forbidden", "echo", "1", "forbidden", _PLAN)
        except DurableError as exc:
            if exc.code != "DATABASE_ERROR":
                raise
        else:
            raise RuntimeError("standby accepted a write before promotion")
        print("synchronous streaming confirmed, standby refused admission")
        client = _client(source)
        done = client.submit("done", "echo", "1", "done", _PLAN)
        _dispatch(source, "done", done["run_id"])
        pending = client.submit("pending", "echo", "1", "pending", _PLAN)
        runner = replace(source, user="runner")
        token = Registry(runner, "lab").register("old", ["echo@1"], 120)
        claim = runner.call("claim_task", "lab", "old", token, "echo@1", 3, '["echo"]')
        if not claim or claim["payload"] != "pending":
            raise RuntimeError("missing in-flight claim")
        _require_sync(source)
        queued = client.submit("queued", "echo", "1", "queued", _PLAN)
        ledger.write_text(json.dumps(dict(done=done, pending=pending, queued=queued)))
        start = monotonic()
        # Fence before promotion. Immediate shutdown omits the clean checkpoint.
        _command("pg_ctl", "-D", str(primary), "-w", "-m", "immediate", "stop")
        try:
            client.submit("offline", "echo", "1", "offline", _PLAN)
        except DurableError as exc:
            if exc.code not in {"UNSAFE_SOCKET", "DATABASE_UNAVAILABLE"}:
                raise
            print(f"former primary refused admission: {exc.code}")
        else:
            raise RuntimeError("former primary still accepting writes")
        _command("pg_ctl", "-D", str(standby), "-w", "promote")
        if _scalar(peer, "SELECT pg_is_in_recovery()"):
            raise RuntimeError("promotion incomplete")
        _reconcile(peer, json.loads(ledger.read_text()))
        current = _client(peer)
        if (
            current.result(done["run_id"]) != {"echo": "done"}
            or current.status(pending["run_id"])["state"] != "running"
            or current.status(queued["run_id"])["state"] != "queued"
            or current.submit("queued", "echo", "1", "queued", _PLAN) != queued
        ):
            raise RuntimeError("inconsistent recovery, keep workers stopped")
        print(f"3/3 receipts reconciled after {monotonic() - start:.3f}s")
        seen: list[tuple[str, str]] = []

        def echo(payload: str, prior: object, key: str) -> str:
            # Count every dispatch, including failures that trigger a retry.
            seen.append((payload, key))
            if payload == "pending":
                try:
                    replacement.call(
                        "finish_task",
                        "lab",
                        "old",
                        token,
                        claim["task_id"],
                        claim["generation"],
                        "success",
                        '"late"',
                    )
                except DurableError as exc:
                    if exc.code != "STALE_LEASE":
                        raise
                else:
                    raise RuntimeError("accepted stale completion")
            return payload

        replacement = replace(peer, user="runner")
        with DurableWorker(
            replacement, "lab", "new", "echo", "1", {"echo": echo}
        ) as worker:
            deadline = monotonic() + 12
            while len(seen) < 2 and monotonic() < deadline:
                if not worker.run_once():
                    sleep(0.1)
            if (
                worker.run_once()
                or sorted(payload for payload, _ in seen) != ["pending", "queued"]
                or ("pending", claim["task_id"]) not in seen
            ):
                raise RuntimeError("unexpected post-promotion dispatch")
        for key, receipt in json.loads(ledger.read_text()).items():
            if current.result(receipt["run_id"]) != {"echo": key}:
                raise RuntimeError("result mismatch")
        _reconcile(peer, json.loads(ledger.read_text()))
        print(f"3/3 results, stale write refused after {monotonic() - start:.3f}s")
    print("both servers stopped")


if __name__ == "__main__":
    main()
