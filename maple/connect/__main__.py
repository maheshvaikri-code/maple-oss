# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-user operator CLI for a private demo workspace."""

import argparse
import json
import os
import sqlite3
import stat
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

from . import (
    ConnectError,
    Gateway,
    SQLiteAudit,
    business_inventory,
    chat,
    connector_inventory,
    data_inventory,
    developer_inventory,
    email,
    local_operations,
    messaging,
    notify,
    workplace_inventory,
)

_PRINCIPAL = ("demo", "operator")


def _init(root: Path) -> None:
    root.mkdir(mode=0o700)
    (root / "catalog.csv").write_text("id,name\nA1,Bolt\n", encoding="utf-8")
    (root / "records.json").write_text('[{"id":"A1","unit":"box"}]', encoding="utf-8")
    with closing(sqlite3.connect(root / "inventory.sqlite")) as db, db:
        db.execute("CREATE TABLE items(id TEXT PRIMARY KEY,name TEXT,quantity INTEGER)")
        db.execute("INSERT INTO items VALUES('A1','Bolt',24)")
    SQLiteAudit(root / "audit.sqlite")


def _run(args: argparse.Namespace) -> Any:
    if args.command == "inventory":
        return connector_inventory(args.query)
    if args.command == "workplace":
        return workplace_inventory(args.query)
    if args.command == "business":
        return business_inventory(args.query)
    if args.command == "data":
        return data_inventory(args.query)
    if args.command == "devops":
        return developer_inventory(args.query)
    if args.command == "messaging":
        groups = {
            "email": email,
            "chat": chat,
            "notifications": notify,
            "mobile": messaging,
        }
        return [
            {"category": category, "operation": name + ".send", "approval": True}
            for category, module in groups.items()
            for name in sorted(module.__all__)
            if args.query.casefold() in f"{category} {name}.send"
        ]
    root = args.directory
    if args.command == "init":
        _init(root)
        return {"initialized": True}
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or (
        os.name == "posix" and (info.st_mode & 0o077 or info.st_uid != os.getuid())
    ):
        raise ConnectError("private_directory_required")
    journal = root / "audit.sqlite"
    if not journal.is_file():
        raise ConnectError("audit_unavailable")
    audit = SQLiteAudit(journal)
    if args.command == "history":
        return audit.recent(_PRINCIPAL[0])
    ops = local_operations(root)
    gateway = Gateway(ops, [(*_PRINCIPAL, op.name) for op in ops], audit=audit)
    if args.command == "catalog":
        return [
            dict(
                name=op.name,
                description=op.description,
                fields=op.fields,
                approval=op.approval,
            )
            for op in gateway.search(*_PRINCIPAL, args.query)
        ]
    return gateway.call(*_PRINCIPAL, args.operation, {"id": args.id})


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m maple.connect",
        description=__doc__,
        epilog="Start with init ./desk then catalog ./desk",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    inventory = commands.add_parser(
        "inventory", help="List built-in connector contracts and qualification offline"
    )
    inventory.add_argument(
        "query", nargs="?", default="", help="Filter by provider, family or category"
    )
    workplace = commands.add_parser(
        "workplace",
        help="List productivity, collaboration, HR and ITSM readers offline",
    )
    workplace.add_argument(
        "query", nargs="?", default="", help="Filter by category or provider"
    )
    business = commands.add_parser(
        "business", help="List CRM, ERP and finance readers offline"
    )
    business.add_argument(
        "query", nargs="?", default="", help="Filter by category or provider"
    )
    data = commands.add_parser(
        "data", help="List data, storage and cloud readers offline"
    )
    data.add_argument(
        "query", nargs="?", default="", help="Filter by category or provider"
    )
    devops = commands.add_parser(
        "devops", help="List developer metadata readers offline"
    )
    devops.add_argument(
        "query", nargs="?", default="", help="Filter by category or provider"
    )
    providers = commands.add_parser(
        "messaging", help="List supported messaging providers offline"
    )
    providers.add_argument(
        "query", nargs="?", default="", help="Filter by category or name"
    )
    for command, description in (
        ("init", "Create a new private directory of synthetic records"),
        ("catalog", "Search available operations by name or description"),
        ("call", "Look up one row, for example call ./desk inventory.lookup A1"),
        ("history", "Show the latest 50 audit events, newest first"),
    ):
        sub = commands.add_parser(command, help=description, description=description)
        sub.add_argument("directory", type=Path)
        if command == "catalog":
            sub.add_argument("query", nargs="?", default="")
        if command == "call":
            sub.add_argument("operation")
            sub.add_argument("id")
    try:
        print(json.dumps(_run(parser.parse_args()), sort_keys=True, allow_nan=False))
    except ConnectError as error:
        print(error.code, file=sys.stderr)
        return 3
    except FileExistsError:
        print("directory_exists", file=sys.stderr)
        return 4
    except (OSError, sqlite3.Error, ValueError):
        print("workspace_unavailable", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
