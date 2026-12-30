"""Private, disposable Time Travel lab. No site credentials or database."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from contextlib import ExitStack, closing, contextmanager
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from typing import TYPE_CHECKING, Any, Iterator

from maple.durable import Database, DurableClient, DurableWorker
from maple.timetravel import _KEY, _PLAN, _REVIEWER, _VERSION, _WORKFLOW, TimeTravel
from maple.timetravel._scenario import DEFAULTS, STAGES, step
from tests.studio_lab import _cluster

if TYPE_CHECKING:
    from tools.management_studio import StudioServer

_ACTIVE: set[int] = set()
_LOST = 67


@contextmanager
def cluster() -> Iterator[Database]:
    """Only this process can seed the disposable database it created."""
    with TemporaryDirectory(prefix="travel-") as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute("CREATE DATABASE maple_time_travel")
            cur.execute("CREATE ROLE travel_reviewer LOGIN")
        db = replace(owner, database="maple_time_travel")
        db.install()
        _ACTIVE.add(id(db))
        try:
            yield db
        finally:
            _ACTIVE.remove(id(db))


def _worker(socket: str, tenant: str, stage: str, mode: str) -> None:
    db = Database("owner", "maple_time_travel", unix_sock=socket)
    TimeTravel(db, tenant)
    index = STAGES.index(stage)
    crash = mode == "crash" and stage == "offers"

    def handle(payload: Any, prior: dict[str, Any], key: str) -> dict[str, Any]:
        if crash:
            os._exit(_LOST)
        return step(stage, prior[STAGES[index - 1]] if index else {}, payload)

    with DurableWorker(
        db,
        tenant,
        f"{stage}-{mode}",
        _WORKFLOW,
        _VERSION,
        {stage: handle},
        lease_seconds=1 if crash else 10,
    ) as worker:
        deadline = monotonic() + 10
        while not worker.run_once():
            if monotonic() >= deadline:
                raise TimeoutError("No eligible procurement task")
            sleep(0.05)


def _dispatch(socket: str, tenant: str, stage: str, *, crash: bool = False) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from sys import argv\nfrom tests.time_travel_lab import _worker\n"
            "_worker(*argv[1:])",
            socket,
            tenant,
            stage,
            "crash" if crash else "worker",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        env={
            key: os.environ[key] for key in ("PATH", "PYTHONPATH") if key in os.environ
        },
        timeout=30,
    )
    if result.returncode != (_LOST if crash else 0):
        raise RuntimeError(f"Unexpected {stage} worker exit {result.returncode}")


def seed(db: Database, tenant: str, *, crash: bool = False) -> dict[str, Any]:
    """Run a fresh worker per stage, optionally losing the first offers claim."""
    if id(db) not in _ACTIVE or not db.unix_sock:
        raise ValueError("Expected an active disposable cluster")
    travel = TimeTravel(db, tenant)
    travel.install()
    db.grant("owner", tenant, "submitter")
    db.grant("owner", tenant, "worker", f"{_WORKFLOW}@{_VERSION}")
    db.grant(_REVIEWER, tenant, "approver")
    db.define(tenant, _WORKFLOW, _VERSION, _PLAN)
    client = DurableClient(db, tenant)
    uid = client.submit(_KEY, _WORKFLOW, _VERSION, DEFAULTS, _PLAN)["run_id"]
    if client.status(uid)["state"] == "succeeded":
        return travel.capture(uid)
    for stage in STAGES:
        if crash and stage == "offers":
            _dispatch(db.unix_sock, tenant, stage, crash=True)
        if stage == "draft":
            reviewer = DurableClient(replace(db, user=_REVIEWER), tenant)
            status = reviewer.status(uid)
            reviewer.approve(uid, status["revision"], "Synthetic draft only")
        _dispatch(db.unix_sock, tenant, stage)
    return travel.capture(uid)


def server(db: Database, tenant: str) -> StudioServer:
    """Construct a fresh, unstarted tenant-bound loopback listener."""
    from tools._studio_travel import TravelReader
    from tools._workspace_pg import TeamStore
    from tools.management_studio import StudioServer

    return StudioServer(TravelReader(TeamStore(db), tenant))


def main() -> None:
    with cluster() as db:
        seed(db, "red")
        with server(db, "red") as app:
            thread = Thread(target=app.serve_forever, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                print(json.dumps({"url": app.origin, "key": app.token}), flush=True)
                sys.stdin.readline()
            finally:
                app.shutdown()
                thread.join(5)
                if thread.is_alive():
                    raise RuntimeError("Studio failed to stop")


if __name__ == "__main__":
    main()
