"""Offline PostgreSQL 17 drill. Run with python -m tools.durable_restore_drill."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path
from time import monotonic
from typing import Iterator

from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.worker import DurableWorker

_PLAN = [[{"name": "echo", "policy": "pure"}]]


def _command(*args: str) -> None:
    subprocess.run(
        args,
        env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
        check=True,
        timeout=40,
        stdout=subprocess.DEVNULL,
    )


@contextmanager
def _server(data: Path) -> Iterator[Database]:
    # All paths are generated under a fresh private directory. No user DSN.
    ctl = ("pg_ctl", "-w", "-t", "30", "-D", str(data))
    try:
        _command(*ctl, "-l", str(data.parent / "server.log"), "start")
        yield Database("owner", "postgres", unix_sock=str(data / ".s.PGSQL.5432"))
    finally:
        if (data / "postmaster.pid").exists():
            _command(*ctl, "-m", "fast", "stop")


def _client(owner: Database) -> DurableClient:
    return DurableClient(replace(owner, user="sender"), "lab")


def _dispatch(owner: Database, expected: str, run_id: str) -> None:
    with DurableWorker(
        replace(owner, user="runner"),
        "lab",
        "node",
        "echo",
        "1",
        {"echo": lambda payload, prior, key: payload},
    ) as worker:
        if not worker.run_once() or worker.run_once():
            raise RuntimeError("expected exactly one eligible task")
    if _client(owner).result(run_id) != {"echo": expected}:
        raise RuntimeError("unexpected result")


def _reconcile(owner: Database, expected: dict[str, object]) -> None:
    with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
        cur.execute(
            "SELECT jsonb_object_agg(submission_key,jsonb_build_object("
            "'run_id',run_id,'version',version,'accepted_at',created_at)), "
            "count(*) FROM maple_v1.runs"
        )
        actual, count = cur.fetchone()
    if count != len(expected) or actual != expected:
        raise RuntimeError("receipt mismatch, keep workers stopped")


def main() -> None:
    """Exercise refusal, restart and restore without touching an existing cluster."""
    root = Path(tempfile.mkdtemp(prefix="maple-restore-", dir="/tmp"))
    print(f"private drill retained at {root}", flush=True)
    source, backup, restored = root / "source", root / "backup", root / "restored"
    ledger = root / "receipts.json"
    _command(
        "initdb",
        "-D",
        str(source),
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
    if (source / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("use PostgreSQL 17")
    with _server(source) as owner:
        with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
            cur.execute(
                "SELECT current_setting('server_version'),current_setting('fsync'),"
                "current_setting('synchronous_commit'),"
                "current_setting('full_page_writes'),"
                "current_setting('listen_addresses')"
            )
            version, *settings = cur.fetchone()
            if settings != ["on", "on", "on", ""]:
                raise RuntimeError("unexpected durability or listener settings")
            print(
                f"PostgreSQL {version} fsync=on synchronous_commit=on "
                "full_page_writes=on Unix only"
            )
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
            conn.commit()
        owner.install()
        owner.grant("sender", "lab", "submitter")
        owner.grant("runner", "lab", "worker", "echo@1")
        owner.define("lab", "echo", "1", _PLAN)
        client = _client(owner)
        first = client.submit("first", "echo", "1", "first", _PLAN)
        ledger.write_text(json.dumps({"first": first}))

    try:
        client.submit("offline", "echo", "1", "offline", _PLAN)
    except DurableError as exc:
        if exc.code not in {"UNSAFE_SOCKET", "DATABASE_UNAVAILABLE"}:
            raise
        print(f"offline submission refused: {exc.code}")
    else:
        raise RuntimeError("admission while offline")

    start = monotonic()
    with _server(source) as owner:
        _reconcile(owner, json.loads(ledger.read_text()))
        _dispatch(owner, "first", first["run_id"])
        print(f"restart through first result: {monotonic() - start:.3f}s")
        second = client.submit("second", "echo", "1", "second", _PLAN)
        ledger.write_text(json.dumps({"first": first, "second": second}))
        cutoff = monotonic()

    shutil.copytree(source, backup)
    start = monotonic()
    shutil.copytree(backup, restored)
    with _server(restored) as owner:
        try:
            _reconcile(owner, {**json.loads(ledger.read_text()), "missing": first})
        except RuntimeError as exc:
            print(f"negative control: {exc}")
        else:
            raise RuntimeError("failed to detect a missing receipt")
        _reconcile(owner, json.loads(ledger.read_text()))
        owner.install()
        _reconcile(owner, json.loads(ledger.read_text()))
        if _client(owner).result(first["run_id"]) != {"echo": "first"}:
            raise RuntimeError("lost completed result")
        if _client(owner).status(second["run_id"])["state"] != "queued":
            raise RuntimeError("unexpected dispatch before reconciliation")
        now = monotonic()
        print(f"restore through reinstall and reconciliation: {now - start:.3f}s")
        print(f"last admission to reconciliation: {now - cutoff:.3f}s")
        print("2/2 receipts matched before and after reinstall, 0 missing, 0 extra")
        _dispatch(owner, "second", second["run_id"])
    print("queued task completed after reconciliation, both servers stopped")


if __name__ == "__main__":
    main()
