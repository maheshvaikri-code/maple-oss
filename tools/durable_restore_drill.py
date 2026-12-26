"""Offline PostgreSQL 17 drill. Run with python -m tools.durable_restore_drill."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path
from time import monotonic, perf_counter_ns
from typing import Iterator

from maple.durable.client import DurableClient
from maple.durable.coordination import install_coordination
from maple.durable.db import Database, DurableError
from maple.durable.evidence import capture, compare
from maple.durable.exchange import install_exchange
from maple.durable.succession import install_succession
from maple.durable.worker import DurableWorker

_PLAN = [[{"name": "echo", "policy": "pure"}]]


class _ReceiptMismatch(RuntimeError):
    """External acknowledgements and database disagree."""


class _BackupMismatch(RuntimeError):
    """Cold copy diverged from the stopped source."""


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
        raise _ReceiptMismatch("receipt mismatch, keep workers stopped")


def _manifest(root: Path) -> dict[Path, bytes]:
    """Pin exact relative paths and contents, with an empty marker for directories."""
    pending = [root]
    entries = {}
    while pending:
        path = pending.pop()
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            entries[path.relative_to(root)] = b""
            pending.extend(path.iterdir())
        elif stat.S_ISREG(mode):
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            entries[path.relative_to(root)] = digest.digest()
        else:
            raise RuntimeError("unsupported backup entry")
    return entries


@contextmanager
def _verified_server(
    backup: Path, restored: Path, expected: dict[Path, bytes]
) -> Iterator[Database]:
    if _manifest(backup) != expected:
        raise _BackupMismatch("backup mismatch before copy")
    shutil.copytree(backup, restored)
    if _manifest(restored) != expected:
        raise RuntimeError("backup mismatch after copy")
    with _server(restored) as owner:
        yield owner


def _pin_workspace(owner: Database, reference: Path) -> str:
    snapshot = capture(owner, "lab")
    reference.write_bytes(snapshot)
    return hashlib.sha256(snapshot).hexdigest()


def _check_workspace(
    owner: Database, reference: Path, pin: str, receipts: dict[str, object]
) -> None:
    if compare(owner, "lab", reference.read_bytes(), expected_sha256=pin):
        raise RuntimeError("workspace inventory mismatch, keep workers stopped")
    _reconcile(owner, receipts)


def _qualify() -> dict[str, int]:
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
        install_coordination(owner)
        install_succession(owner)
        install_exchange(owner)
        owner.grant(owner.user, "lab", "operator")
        owner.grant("sender", "lab", "submitter")
        owner.grant("runner", "lab", "worker", "echo@1")
        owner.define("lab", "echo", "1", _PLAN)
        client = _client(owner)
        first = client.submit("first", "echo", "1", "first", _PLAN)
        ledger.write_text(json.dumps({"first": first}))
        restart = root / "restart.json"
        restart_pin = _pin_workspace(owner, restart)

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
        _check_workspace(owner, restart, restart_pin, json.loads(ledger.read_text()))
        _dispatch(owner, "first", first["run_id"])
        print(f"restart through first result: {monotonic() - start:.3f}s")
        second = client.submit("second", "echo", "1", "second", _PLAN)
        acknowledged = {"first": first, "second": second}
        ledger.write_text(json.dumps(acknowledged))
        cutoff = monotonic()
        reference = root / "inventory.json"
        pin = _pin_workspace(owner, reference)

    expected = _manifest(source)
    shutil.copytree(source, backup)
    damaged = root / "damaged"
    shutil.copytree(backup, damaged)
    with (damaged / "postgresql.conf").open("ab") as config:
        config.write(b"# changed\n")
    try:
        with _verified_server(damaged, root / "rejected", expected):
            raise RuntimeError("opened a changed backup")
    except _BackupMismatch as exc:
        print(f"negative control: {exc}")

    started = perf_counter_ns()
    with _verified_server(backup, restored, expected) as owner:
        try:
            _reconcile(owner, {**json.loads(ledger.read_text()), "missing": first})
        except _ReceiptMismatch as exc:
            print(f"negative control: {exc}")
        else:
            raise RuntimeError("failed to detect a missing receipt")
        receipts = json.loads(ledger.read_text())
        if receipts != acknowledged:
            raise RuntimeError("external receipt ledger changed")
        _check_workspace(owner, reference, pin, receipts)
        owner.install()
        _check_workspace(owner, reference, pin, receipts)
        if _client(owner).result(first["run_id"]) != {"echo": "first"}:
            raise RuntimeError("lost completed result")
        if _client(owner).status(second["run_id"])["state"] != "queued":
            raise RuntimeError("unexpected dispatch before reconciliation")
        now = monotonic()
        elapsed = (perf_counter_ns() - started) / 1e9
        print(f"restore through reinstall and reconciliation: {elapsed:.3f}s")
        print(f"last admission to reconciliation: {now - cutoff:.3f}s")
        print("2/2 receipts matched before and after reinstall, 0 missing, 0 extra")
        _dispatch(owner, "second", second["run_id"])
        recovery_ns = perf_counter_ns() - started
    print("queued task completed after reconciliation, both servers stopped")
    return {
        "recovery_ns": recovery_ns,
        "acknowledged": len(acknowledged),
        "recovered": len(receipts),
        "verified_files": sum(bool(value) for value in expected.values()),
    }


def main() -> None:
    """Run the private PostgreSQL 17 restore rehearsal."""
    print(json.dumps(_qualify(), sort_keys=True))


if __name__ == "__main__":
    main()
