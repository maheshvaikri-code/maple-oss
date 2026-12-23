"""Synthetic ticket demo for a private, preconfigured PostgreSQL lab.

Run from the repository root with the durable extra and MAPLE_PG_* set.
First, the schema owner pins the plan for the worker's capability.

    steps='[[{"name":"classify","policy":"pure"}],
            [{"name":"post","policy":"keyed","approval":true}]]'
    maple durable --workspace lab define ticket 1 --steps "$steps" --apply

Use a submitter for submit/status and a ticket@1 worker for work.

    python -m examples.durable_ticket submit request-1
    python -m examples.durable_ticket work tickets.sqlite
    python -m examples.durable_ticket status RUN_ID

Have an independent approver approve the displayed revision via the durable CLI.
Then simulate a process crash after the local ticket service commits.

    python -m examples.durable_ticket work tickets.sqlite --crash
    python -m examples.durable_ticket work tickets.sqlite
    python -m examples.durable_ticket status RUN_ID

The crash exits with code 86. Allow one second for lease expiry before
recovery. Use the same SQLite file throughout. To exercise reconciliation,
first define ticket-opaque version 1 with the post policy set to opaque.
Grant ticket-opaque@1, use a new key and add --opaque before each subcommand.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4


def post_update(ledger: Path, key: str, category: str, opaque: bool) -> int:
    """Record each delivery and return the ticket service's update ID."""
    with closing(sqlite3.connect(ledger)) as service, service:
        service.execute("CREATE TABLE IF NOT EXISTS calls (effect_key TEXT NOT NULL)")
        service.execute(
            "CREATE TABLE IF NOT EXISTS updates "
            "(id INTEGER PRIMARY KEY, effect_key TEXT UNIQUE, category TEXT NOT NULL)"
        )
        service.execute("INSERT INTO calls VALUES (?)", (key,))
        # The calls insert holds SQLite's write lock throughout this check.
        if not opaque:
            row = service.execute(
                "SELECT id, category FROM updates WHERE effect_key = ?", (key,)
            ).fetchone()
            if row:
                if row[1] != category:
                    raise ValueError(
                        "Ticket update key reused with a different category"
                    )
                return int(row[0])
        cursor = service.execute(
            "INSERT INTO updates (effect_key, category) VALUES (?, ?)",
            (None if opaque else key, category),
        )
        if cursor.lastrowid is None:
            raise RuntimeError("Ticket service did not return an update ID")
        return cursor.lastrowid


def _classify(payload: dict, prior: dict, effect_key: str) -> str:
    return "access" if "login" in payload["subject"] else "general"


def main() -> None:
    from maple.durable.client import DurableClient
    from maple.durable.db import Database
    from maple.durable.worker import DurableWorker

    parser = argparse.ArgumentParser(description="Process one synthetic lab ticket")
    parser.add_argument("--opaque", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("submit").add_argument("key")
    commands.add_parser("status").add_argument("run_id")
    work = commands.add_parser("work")
    work.add_argument("ledger", type=Path)
    work.add_argument("--crash", action="store_true", help="exit after service commit")
    args = parser.parse_args()
    workflow = "ticket-opaque" if args.opaque else "ticket"
    db = Database.from_env()
    client = DurableClient(db, "lab")
    if args.command == "submit":
        policy = "opaque" if args.opaque else "keyed"
        receipt = client.submit(
            args.key,
            workflow,
            "1",
            {"subject": "Test login issue"},
            [
                [{"name": "classify", "policy": "pure"}],
                [{"name": "post", "policy": policy, "approval": True}],
            ],
        )
        print(json.dumps(receipt))
    elif args.command == "status":
        print(json.dumps(client.status(args.run_id), indent=2))
        print(json.dumps(client.history(args.run_id), indent=2))
    else:

        def post(payload: dict, prior: dict, effect_key: str) -> int:
            update_id = post_update(
                args.ledger, effect_key, prior["classify"], args.opaque
            )
            if args.crash:
                os._exit(86)
            return update_id

        with DurableWorker(
            db,
            "lab",
            f"demo-{uuid4().hex}",
            workflow,
            "1",
            {"classify": _classify, "post": post},
            lease_seconds=1,
        ) as worker:
            print(json.dumps({"claimed": worker.run_once()}))


if __name__ == "__main__":
    main()
