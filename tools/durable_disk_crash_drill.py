"""Run python -m tools.durable_disk_crash_drill on macOS with PostgreSQL 17.

Exercise database crash recovery on local APFS storage, without cutting host power.
"""

from __future__ import annotations

import json
import plistlib
import re
import subprocess
import tempfile
from pathlib import Path

from maple.durable import Database, DurableError

from .durable_replication_drill import _scalar
from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)


def _disk(root: Path) -> str:
    listing = subprocess.check_output(["df", "-P", str(root)], text=True, timeout=10)
    device = listing.splitlines()[-1].split()[0]
    if not re.fullmatch(r"/dev/disk[0-9]+s[0-9]+", device):
        raise RuntimeError("expected a local macOS disk")
    info = plistlib.loads(
        subprocess.check_output(["diskutil", "info", "-plist", device], timeout=10)
    )
    if (
        not info.get("APFSPhysicalStores")
        or info.get("Internal") is not True
        or info.get("BusProtocol") in (None, "Disk Image", "RAM Disk")
    ):
        raise RuntimeError("expected disk-backed APFS")
    return device


def _require_redo(log: str) -> None:
    if not re.search(
        r"automatic recovery in progress.*redo starts at .*redo done at ", log, re.S
    ):
        raise RuntimeError("missing WAL recovery evidence on restart")


def _crash(owner: Database, data: Path, queued: object) -> None:
    client = _client(owner)
    stopped = False
    try:
        with client.db._transaction() as cur:
            cur.execute(
                """SELECT maple_v1.submit_run('lab','unfinished','echo','1',
                   '"unfinished"',%s)""",
                (json.dumps(_PLAN),),
            )
            if not cur.fetchone()[0]["run_id"]:
                raise RuntimeError("no in-flight submission")
            # Replay generates a synchronous WAL write after the open insert,
            # without contending for its workspace capacity lock.
            if client.submit("queued", "echo", "1", "queued", _PLAN) != queued:
                raise RuntimeError("receipt changed before crash")
            if not _scalar(
                owner,
                """
                SELECT count(*)=1 FROM pg_stat_activity
                 WHERE usename='sender' AND state='idle in transaction'
                   AND backend_xid IS NOT NULL
                """,
            ):
                raise RuntimeError("missing open sender transaction")
            _command("pg_ctl", "-D", str(data), "-w", "-m", "immediate", "stop")
            stopped = True
    except DurableError as exc:
        if not stopped or exc.code != "DATABASE_ERROR":
            raise
    else:
        raise RuntimeError("open transaction survived immediate shutdown")


def main() -> None:
    """Reconcile receipts before allowing any new dispatch on the restarted server."""
    root = Path(tempfile.mkdtemp(prefix="maple-crash-", dir="/tmp"))
    print(f"private crash lab retained at {root}", flush=True)
    print(f"APFS device {_disk(root)}")
    data, ledger, log = root / "data", root / "receipts.json", root / "server.log"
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
        if not _scalar(
            owner,
            """
            SELECT current_setting('fsync')='on'
               AND current_setting('full_page_writes')='on'
               AND current_setting('synchronous_commit')='on'
               AND current_setting('listen_addresses')=''
        """,
        ):
            raise RuntimeError("unexpected durability or listener settings")
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
        owner.install()
        owner.grant("sender", "lab", "submitter")
        owner.grant("runner", "lab", "worker", "echo@1")
        owner.define("lab", "echo", "1", _PLAN)
        client = _client(owner)
        done = client.submit("done", "echo", "1", "done", _PLAN)
        _dispatch(owner, "done", done["run_id"])
        queued = client.submit("queued", "echo", "1", "queued", _PLAN)
        ledger.write_text(json.dumps(dict(done=done, queued=queued)))
        _crash(owner, data, queued)
    offset = log.stat().st_size
    with _server(data) as owner:
        _require_redo(log.read_bytes()[offset:].decode())
        print(
            "immediate shutdown with open submission, same-directory WAL redo confirmed"
        )
        _reconcile(owner, json.loads(ledger.read_text()))
        client = _client(owner)
        if (
            client.result(done["run_id"]) != {"echo": "done"}
            or client.status(queued["run_id"])["state"] != "queued"
        ):
            raise RuntimeError("lost result or changed queued state")
        _dispatch(owner, "queued", queued["run_id"])
        _reconcile(owner, json.loads(ledger.read_text()))
    print("2/2 receipts and results, unfinished submission absent, server stopped")


if __name__ == "__main__":
    main()
