"""Rehearse an echo@1 worker rollback on a private PostgreSQL 17 authority."""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path
from typing import Mapping

from maple.durable import Database

from .durable_replication_drill import _scalar
from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)
from .durable_upgrade_drill import _previous

_VERSION = "MAPLE v2.3.0.dev0+ge40f6ea"
_QUEUED = ["accepted", "queued"]
_COMPLETE = _QUEUED + ["claimed", "completed", "succeeded"]


def _check_history(
    events: list[dict[str, object]], prefix: list[dict[str, object]]
) -> None:
    if (
        events[: len(prefix)] != prefix
        or [event["kind"] for event in events] != _COMPLETE
    ):
        raise RuntimeError("completion history mismatch")


def _resume(
    db: Database,
    cli: Path,
    receipts: Mapping[str, dict[str, str]],
    done: list[dict[str, object]],
    pending: list[dict[str, object]],
) -> None:
    if _previous(cli, db, "runner", "--version") != _VERSION:
        raise RuntimeError("unexpected previous version")
    _reconcile(db, dict(receipts))
    if not _scalar(
        db,
        """
        SELECT count(*)=2 FROM maple_v1.runs
        JOIN maple_v1.definitions USING (workspace, workflow, version)
        WHERE workspace='lab' AND workflow='echo' AND version='1'
          AND plan='[[{"name":"echo","policy":"pure"}]]'::jsonb
          AND principal='sender' AND payload=to_jsonb(submission_key)
    """,
    ):
        raise RuntimeError("incompatible plan or inputs")
    client = _client(db)
    first, second = receipts["done"]["run_id"], receipts["pending"]["run_id"]
    _check_history(done, [])
    if client.history(first) != done:
        raise RuntimeError("completed history mismatch")
    if client.result(first) != {"echo": "done"}:
        raise RuntimeError("completed result mismatch")
    if client.status(second)["state"] != "queued":
        raise RuntimeError("unexpected pending state")
    if client.history(second) != pending or [e["kind"] for e in pending] != _QUEUED:
        raise RuntimeError("queued history mismatch")

    worker = (
        "durable",
        "--workspace",
        "lab",
        "worker",
        "--agent-id",
        "rollback",
        "--once",
    )
    if _previous(cli, db, "runner", *worker) != {"processed": 1}:
        raise RuntimeError("previous worker did not process one task")
    after = client.history(second)
    _check_history(after, pending)
    if client.result(second) != {"echo": "pending"}:
        raise RuntimeError("resumed result mismatch")
    if _previous(cli, db, "runner", *worker) != {"processed": 0}:
        raise RuntimeError("unexpected extra work")
    _reconcile(db, dict(receipts))
    for key, history in (("done", done), ("pending", after)):
        rid = receipts[key]["run_id"]
        if client.history(rid) != history or client.result(rid) != {"echo": key}:
            raise RuntimeError("result or history changed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-cli", type=Path, required=True)
    cli = parser.parse_args().previous_cli
    if not cli.is_absolute() or not cli.is_file() or not os.access(cli, os.X_OK):
        parser.error("supply a trusted absolute executable path")
    root = Path(tempfile.mkdtemp(prefix="maple-rollback-", dir="/tmp"))
    print(f"private lab retained at {root}", flush=True)
    data = root / "data"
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
    with _server(data) as db:
        db.install()
        with db._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
        db.grant("sender", "lab", "submitter")
        db.grant("runner", "lab", "worker", "echo@1")
        db.define("lab", "echo", "1", _PLAN)
        client = _client(db)
        first = client.submit("done", "echo", "1", "done", _PLAN)
        _dispatch(db, "done", first["run_id"])
        second = client.submit("pending", "echo", "1", "pending", _PLAN)
        receipts = {"done": first, "pending": second}
        done = client.history(first["run_id"])
        pending = client.history(second["run_id"])
        print("PostgreSQL 17 frozen with one completed and one queued run")

    # Restart the same authority with no other writers or schema changes.
    with _server(data) as db:
        try:
            _resume(db, cli, {"done": first, "pending": first}, done, pending)
        except RuntimeError as exc:
            if str(exc) != "receipt mismatch, keep workers stopped":
                raise
            print(f"negative control: {exc}")
        else:
            raise RuntimeError("accepted a substituted receipt")
        _resume(db, cli, receipts, done, pending)
        print(
            f"{_VERSION} processed 1 then 0, "
            "both receipts, results and histories verified"
        )
    print("worker rollback complete, authority stopped")


if __name__ == "__main__":
    main()
