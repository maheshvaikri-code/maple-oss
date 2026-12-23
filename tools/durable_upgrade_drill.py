"""Upgrade a synthetic pre-existing runtime, then rehearse isolated rollback.

Supply the absolute path to a trusted prior environment's maple executable.
The only supported predecessor for this lab is the 3997834 pilot wheel.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path
from time import sleep
from typing import Any

from maple.durable import Database, DurableClient, DurableError

from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)


def _previous(executable: Path, db: Database, role: str, *args: str) -> Any:
    result = subprocess.run(
        [str(executable), *args],
        cwd=executable.parent,
        env={
            "PATH": os.environ["PATH"],
            "MAPLE_PG_SOCKET": str(db.unix_sock),
            "MAPLE_PG_USER": role,
            "MAPLE_PG_DATABASE": "postgres",
        },
        check=True,
        stdout=subprocess.PIPE,
        timeout=20,
        text=True,
    )
    if args == ("--version",):
        return result.stdout.strip()
    return json.loads(result.stdout)


def _require_refusal(db: Database) -> None:
    try:
        _client(db).submit("old", "echo", "1", "old", _PLAN)
    except DurableError as exc:
        if exc.code != "SCHEMA_UPGRADE_REQUIRED":
            raise
        print("old schema refused:", exc.code)
    else:
        raise RuntimeError("client accepted a replay without migration")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-cli", type=Path, required=True)
    cli = parser.parse_args().previous_cli
    if not cli.is_absolute() or not cli.is_file():
        parser.error("supply a trusted absolute executable path")
    root = Path(tempfile.mkdtemp(prefix="maple-upgrade-", dir="/tmp"))
    print(f"private lab retained at {root}", flush=True)
    source, rollback = root / "source", root / "rollback"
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
        raise RuntimeError("PostgreSQL 17 required")
    command = ("durable", "--workspace", "lab")
    with _server(source) as db:
        version = _previous(cli, db, "owner", "--version")
        if version != "MAPLE v2.3.0.dev0+g3997834":
            raise RuntimeError("unexpected predecessor")
        print(version)
        _previous(cli, db, "owner", "durable", "install")
        with db._transaction() as cur:
            for name in ("sender", "runner", "observer"):
                cur.execute(f"CREATE ROLE {name} LOGIN")
        db.grant("sender", "lab", "submitter")
        db.grant("runner", "lab", "worker", "echo@1")
        db.grant("observer", "lab", "operator")
        db.define("lab", "echo", "1", _PLAN)
        original = _previous(
            cli, db, "sender", *command, "submit", "--key", "old", "--payload", '"old"'
        )
        ledger = {"old": original}
        rid = original["run_id"]
        before = _client(db).history(rid)
        _require_refusal(db)
        _reconcile(db, ledger)
    # No writes are admitted between this checkpoint and the upgrade.
    shutil.copytree(source, rollback)
    with _server(source) as db:
        db.install()
        _reconcile(db, ledger)
        client = _client(db)
        if (
            client.history(rid) != before
            or client.submit("old", "echo", "1", "old", _PLAN) != original
        ):
            raise RuntimeError("migration changed run")
        operator = DurableClient(replace(db, user="observer"), "lab")
        sleep(31)
        for _ in range(2):
            stats = operator.get_statistics()
            if (
                stats["ready_depth"] != 1
                or stats["oldest_eligible_seconds"] <= 30
                or stats["live_agents"]
            ):
                raise RuntimeError("missing stalled-work alert")
            print("stalled work detected", stats["oldest_eligible_seconds"])
            sleep(1)
        _previous(
            cli, db, "runner", *command, "worker", "--agent-id", "old-worker", "--once"
        )
        if client.result(rid) != {"echo": "old"} or any(
            operator.get_statistics().values()
        ):
            raise RuntimeError("previous worker failed or alert not cleared")
        print("old worker on upgraded authority completed, alert cleared")
        new = client.submit("new", "echo", "1", "new", _PLAN)
        ledger["new"] = new
        _dispatch(db, "new", new["run_id"])
        _reconcile(db, ledger)
        print("upgraded authority verified both receipts")
    # Never start a worker on the rollback copy. The new receipt is missing.
    with _server(rollback) as old:
        state = _previous(cli, old, "sender", *command, "status", rid)
        if state["state"] != "queued" or _client(old).history(rid) != before:
            raise RuntimeError("invalid backup")
        _reconcile(old, {"old": original})
        try:
            _reconcile(old, ledger)
        except RuntimeError as exc:
            print("rollback blocked:", exc)
        else:
            raise RuntimeError("rollback lost a receipt undetected")
    # A failed in-place rollback can leave newer objects behind. Test a
    # disposable copy only, with all writers stopped.
    downgraded = root / "downgraded"
    shutil.copytree(source, downgraded)
    with _server(downgraded) as old:
        _previous(cli, old, "owner", "durable", "install")
        _require_refusal(old)
        _reconcile(old, ledger)
        print("in-place downgrade refused without changing receipts")
    with _server(source) as db:
        _reconcile(db, ledger)
        for key, receipt in ledger.items():
            if _client(db).result(receipt["run_id"]) != {"echo": key}:
                raise RuntimeError("result missing after restart")
    print("authoritative results intact, all servers stopped")


if __name__ == "__main__":
    main()
