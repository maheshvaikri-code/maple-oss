# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Synthetic ticket recovery in a private, retained PostgreSQL 17 lab."""

from __future__ import annotations

import os
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
from typing import Any, Iterator

from maple.durable import Database, DurableClient, DurableError, DurableWorker


def _postgres_bin() -> Path:
    """Require a trusted PATH and one matching, non-writable tool directory."""
    init = shutil.which("initdb")
    if not init or not Path(init).is_absolute():
        raise DurableError("DRILL_POSTGRES_REQUIRED")
    directory = Path(init).resolve().parent
    for name in ("initdb", "postgres", "pg_ctl"):
        tool = directory / name
        if not tool.is_file() or not os.access(tool, os.X_OK):
            raise DurableError("DRILL_POSTGRES_REQUIRED")
        if tool.is_symlink():
            raise DurableError("DRILL_UNTRUSTED_POSTGRES")
        for path in (tool, *tool.parents):
            info = path.stat()
            # A sticky ancestor such as /tmp protects the owned child.
            sticky = path != tool and path != directory and info.st_mode & stat.S_ISVTX
            if info.st_uid not in (0, os.geteuid()) or (
                info.st_mode & 0o022 and not sticky
            ):
                raise DurableError("DRILL_UNTRUSTED_POSTGRES")
    return directory


@contextmanager
def _cluster(root: Path, tools: Path) -> Iterator[Database]:
    data = root / "data"

    def command(name: str, *args: str) -> None:
        subprocess.run(
            [str(tools / name), "-D", str(data), *args],
            cwd=root,
            env={"PATH": os.defpath, "LC_ALL": "C"},
            capture_output=True,
            check=True,
            timeout=40,
        )

    command(
        "initdb",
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
        raise DurableError("DRILL_POSTGRES_17_REQUIRED")
    try:
        command("pg_ctl", "-w", "-t", "30", "-l", str(root / "server.log"), "start")
        yield Database("owner", "postgres", unix_sock=str(data / ".s.PGSQL.5432"))
    finally:
        if (data / "postmaster.pid").exists():
            command("pg_ctl", "-w", "-t", "30", "-m", "fast", "stop")


def _post(ledger: Path, key: str, opaque: bool) -> int:
    """One transaction counts deliveries separately from visible updates."""
    with closing(sqlite3.connect(ledger)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS calls (key TEXT NOT NULL)")
        db.execute(
            "CREATE TABLE IF NOT EXISTS updates "
            "(id INTEGER PRIMARY KEY, key TEXT UNIQUE)"
        )
        db.execute("INSERT INTO calls VALUES (?)", (key,))
        # NULL keys deliberately allow every opaque delivery through.
        db.execute(
            "INSERT INTO updates(key) VALUES (?) ON CONFLICT(key) DO NOTHING",
            (None if opaque else key,),
        )
        if opaque:
            return int(db.execute("SELECT last_insert_rowid()").fetchone()[0])
        row = db.execute("SELECT id FROM updates WHERE key = ?", (key,)).fetchone()
        return int(row[0])


def _check_ledger(ledger: Path, key: str, opaque: bool, calls: int) -> None:
    try:
        with closing(sqlite3.connect(ledger)) as db:
            deliveries = db.execute("SELECT key FROM calls").fetchall()
            updates = db.execute("SELECT id, key FROM updates").fetchall()
    except sqlite3.Error as exc:
        raise DurableError("DRILL_PROVIDER_UNAVAILABLE") from exc
    if deliveries != [(key,)] * calls or updates != [(1, None if opaque else key)]:
        raise DurableError("DRILL_PROVIDER_MISMATCH")


def _worker(root: Path, policy: str, crash: bool) -> DurableWorker:
    db = Database("runner", "postgres", unix_sock=str(root / "data/.s.PGSQL.5432"))

    def post(payload: dict[str, Any], prior: dict[str, Any], key: str) -> int:
        update = _post(root / f"{policy}.sqlite", key, policy == "opaque")
        if crash:
            os.kill(os.getpid(), signal.SIGKILL)
        return update

    return DurableWorker(
        db,
        "lab",
        f"{policy}-{'first' if crash else 'next'}",
        f"ticket-{policy}",
        "1",
        {"post": post},
        lease_seconds=1,
    )


def _crash(root: Path, policy: str) -> None:
    # Import the same package in a clean interpreter, including in source builds.
    child = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys\nsys.path.insert(0, sys.argv[1])\n"
            "from pathlib import Path\nfrom maple.harness.drill import _worker\n"
            "with _worker(Path.cwd(), sys.argv[2], True) as worker: worker.run_once()",
            str(Path(__file__).resolve().parents[2]),
            policy,
        ],
        cwd=root,
        env={"PATH": os.defpath},
        capture_output=True,
        timeout=20,
    )
    if child.returncode != -signal.SIGKILL:
        raise DurableError("DRILL_CRASH_FAILED")


def _scenario(root: Path, owner: Database, policy: str) -> dict[str, Any]:
    workflow = f"ticket-{policy}"
    opaque = policy == "opaque"
    ledger = root / f"{policy}.sqlite"
    steps = [[{"name": "post", "policy": policy, "approval": True}]]
    owner.define("lab", workflow, "1", steps)
    owner.grant("runner", "lab", "worker", f"{workflow}@1")
    client = DurableClient(replace(owner, user="sender"), "lab")
    approver = DurableClient(replace(owner, user="reviewer"), "lab")

    def submit() -> Any:
        return client.submit(policy, workflow, "1", {"ticket": "demo"}, steps)

    receipt = submit()
    run_id = receipt["run_id"]
    pending = client.status(run_id)
    if pending["state"] != "awaiting_approval":
        raise DurableError("DRILL_APPROVAL_MISSING")
    approver.approve(run_id, pending["revision"], "Synthetic ticket reviewed")
    _crash(root, policy)
    running = client.status(run_id)
    if running["state"] != "running":
        raise DurableError("DRILL_CRASH_FAILED")
    key = running["tasks"][0]["task_id"]
    _check_ledger(ledger, key, opaque, 1)

    expected = "needs_reconciliation" if opaque else "succeeded"
    with _worker(root, policy, False) as worker:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            worker.run_once()
            status = client.status(run_id)
            if status["state"] == expected:
                break
            time.sleep(0.05)
        else:
            raise DurableError("DRILL_RECOVERY_TIMEOUT")
        if submit() != receipt or worker.run_once() or client.status(run_id) != status:
            raise DurableError("DRILL_REPLAY_MISMATCH")

    calls = 1 if opaque else 2
    _check_ledger(ledger, key, opaque, calls)
    if not opaque and client.result(run_id) != {"post": 1}:
        raise DurableError("DRILL_RESULT_MISMATCH")
    return {
        "run_id": run_id,
        "state": expected,
        "approved": True,
        "receipt_replayed": True,
        "calls": calls,
        "updates": 1,
    }


def _private_lab() -> Path:
    """Create a retained cluster only below a trusted local temporary root."""
    parent = Path(tempfile.gettempdir()).resolve(strict=True)
    # pg_ctl uses Unix sockets with a short platform-dependent path limit.
    if len(os.fsencode(parent)) > 56:
        raise DurableError("DRILL_TEMP_PATH_TOO_LONG")
    for path in (parent, *parent.parents):
        info = path.stat()
        if info.st_uid not in (0, os.geteuid()) or (
            info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX
        ):
            raise DurableError("DRILL_UNTRUSTED_TEMP")
    return Path(tempfile.mkdtemp(prefix="maple-harness-", dir=parent))


def run_drill() -> dict[str, Any]:
    """Run both crash cases, stop PostgreSQL and retain only a synthetic lab."""
    if sys.version_info < (3, 11):
        raise DurableError("DURABLE_REQUIRES_PYTHON_311")
    if os.name != "posix" or os.geteuid() == 0:
        raise DurableError("DRILL_REQUIRES_UNPRIVILEGED_UNIX")
    if find_spec("pg8000") is None:
        raise DurableError("DURABLE_DRIVER_MISSING")
    tools = _postgres_bin()
    root = _private_lab()
    with _cluster(root, tools) as owner:
        owner.install()
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE reviewer LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
        owner.grant("sender", "lab", "submitter")
        owner.grant("reviewer", "lab", "approver")
        keyed = _scenario(root, owner, "keyed")
        opaque = _scenario(root, owner, "opaque")
    return {"passed": True, "keyed": keyed, "opaque": opaque, "lab": str(root)}
