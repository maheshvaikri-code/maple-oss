"""Local project catalog with explicit, read-only Studio reporting sources."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from threading import Thread
from typing import Any, Iterator, Sequence

from maple.durable import Database, DurableError
from tools._studio_data import StudioData
from tools._studio_directory import Conflict
from tools._studio_project_router import Router
from tools._studio_projects import Projects
from tools.management_studio import StudioServer
from tools.studio_fleet import runtime_database


class _ReadOnly(Database):
    """Keep even role validation and historical policy reads read-only."""

    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        with super()._transaction() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            yield cursor


def _fingerprint(db: Database) -> str:
    endpoint = os.path.realpath(db.unix_sock or "")
    return hashlib.sha256((endpoint + "\0" + db.database).encode()).hexdigest()


def _local(db: Database) -> None:
    if db.host or not db.unix_sock or not Path(db.unix_sock).is_absolute():
        raise ValueError("Expected an absolute Unix socket")


def connect(root: Path, bindings: Sequence[Sequence[str]], stack: ExitStack) -> Router:
    """One trusted operator explicitly provides both scoped database logins."""
    if not bindings or len(bindings) > 32 or bindings[0][2] != "development":
        raise ValueError("Start with a development binding")
    operator = _ReadOnly(**vars(Database.from_env()))
    runtime = _ReadOnly(**vars(runtime_database()))
    _local(operator)
    _local(runtime)
    reviewer = replace(
        operator,
        user=os.environ["MAPLE_REVIEW_USER"],
        password=os.getenv("MAPLE_REVIEW_PASSWORD"),
    )
    reader = replace(
        operator,
        user=os.environ["MAPLE_REPORT_USER"],
        password=os.getenv("MAPLE_REPORT_PASSWORD"),
    )
    if len({operator.user, reviewer.user, reader.user, runtime.user}) != 4:
        raise ValueError("Use distinct database principals")
    seen: set[str] = set()
    groups: dict[tuple[str, str, str], dict[str, StudioData]] = {}
    for org, name, stage, policy, jobs in bindings:
        key = (org, name, stage)
        if key in groups or stage not in ("development", "staging", "production"):
            raise ValueError("Duplicate or unknown project environment")
        for database in (policy, jobs):
            if not re.fullmatch("[a-z][a-z0-9_]{0,62}", database) or database in seen:
                raise ValueError("Use distinct local databases")
            seen.add(database)
        group = {}
        for role, login in (("author", operator), ("reviewer", reviewer)):
            source = StudioData(
                tenant=org,
                workspace=name,
                role=role,
                operator=replace(login, database=policy),
                reporting=replace(reader, database=policy),
                runtime=replace(runtime, database=jobs),
            )
            stack.callback(source.close)
            source.snapshot()
            group[role] = source
        groups[key] = group
    catalog = Projects(root, lab=False, org=bindings[0][0], name=bindings[0][1])
    stack.callback(catalog.close)
    router = Router(catalog)
    scopes = catalog.configure(
        {
            context: (
                _fingerprint(pair["author"]._operator),
                _fingerprint(pair["author"]._runtime),
            )
            for context, pair in groups.items()
        }
    )
    router.sources = {scopes[key]: pair for key, pair in groups.items()}
    return router


def listen(router: Router, stack: ExitStack) -> dict[str, StudioServer]:
    listeners = {}
    for role, source in router.sources[router.catalog.default].items():
        host = stack.enter_context(StudioServer(source))
        router.attach(host)
        worker = Thread(target=host.serve_forever)
        worker.start()
        stack.callback(worker.join)
        stack.callback(host.shutdown)
        listeners[role] = host
    return listeners


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument(
        "--bind",
        action="append",
        nargs=5,
        required=True,
        metavar=("ORG", "PROJECT", "ENV", "POLICY_DB", "RUNTIME_DB"),
    )
    args = parser.parse_args()
    with ExitStack() as stack:
        try:
            hosts = listen(connect(args.catalog, args.bind, stack), stack)
        except (ValueError, KeyError, OSError, DurableError, Conflict, PermissionError):
            parser.error(
                "Check the private directory, bindings and local database roles."
            )
        for role, host in hosts.items():
            print(role, host.origin, "Session key", host.token, flush=True)
        try:
            input("Keep keys private. Press Enter to end both sessions. ")
        except (KeyboardInterrupt, EOFError):
            pass


if __name__ == "__main__":
    main()
