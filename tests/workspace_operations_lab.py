"""Private operator exercise with an optional failed synthetic router."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from time import monotonic, sleep
from typing import Any

from maple.durable import Database, DurableError
from tests.workspace_runtime_lab import NODES, cluster, launch
from tools._workspace_engine import worker
from tools._workspace_enterprise import Enterprise
from tools._workspace_operations import provision
from tools._workspace_pg import TeamStore
from tools._workspace_runtime import DATABASE


def fail_router(db: Database) -> None:
    def fail(*args: Any) -> None:
        raise ValueError

    team = Enterprise(TeamStore(db), None, None, None, True)
    body = dict(
        threadId="sample",
        runId="blocked",
        question="What is the refund policy?",
        document="",
    )
    with worker(db, "red", None, "router", "drill", fail) as router, ThreadPoolExecutor(
        1
    ) as pool:
        task = pool.submit(team.work, "red", "alice", body)
        deadline = monotonic() + 20
        while not task.done() and monotonic() < deadline:
            if not router.run_once():
                sleep(0.05)
        try:
            task.result(timeout=3)
        except DurableError as error:
            if error.code == "WORKFLOW_FAILED":
                return
            raise
        raise RuntimeError("Expected a terminal router failure")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--failed-router", action="store_true")
    args = parser.parse_args()
    with cluster() as env, launch(env, initialize=True) as a, launch(
        env
    ) as b, ExitStack() as stack:
        db = Database("owner", DATABASE, unix_sock=env["MAPLE_PG_SOCKET"])
        keys = provision(db)
        if args.failed_router:
            fail_router(db)
        for node in NODES:
            stack.enter_context(launch(env, node))
        print(
            json.dumps(dict(gateways=[a, b], socket=db.unix_sock, operators=keys)),
            flush=True,
        )
        sys.stdin.readline()


if __name__ == "__main__":
    main()
