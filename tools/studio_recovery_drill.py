"""Exercise independent and combined gateway and writer loss on synthetic work."""

from __future__ import annotations

import json
import os
import secrets
from contextlib import ExitStack
from time import monotonic
from typing import Callable, ContextManager

from maple.durable import Database
from tools._studio_channel import Channel
from tools._studio_gateway import HOSTS, Workers, gateway, local_workers
from tools._studio_lifecycle import Life
from tools._studio_replica import replica
from tools._studio_residents import _attach


def _populate(db: Database, token: str) -> Life:
    life = Life(db, "demo", "lab")
    host = dict(tenant="demo", skill="square", slots=1)
    policy = dict(hosts={name: host for name in HOSTS}, quotas={"demo": 1}, attempts=2)
    life.install(policy, "embedded", token)
    life.stage(secrets.token_hex(32))
    life.command("author", "a" * 32, dict(op="life_rotate", version=1))
    for index in range(2):
        life.submit(f"b{index}", _jobs(index))
    return life


def _jobs(index: int) -> list[dict]:
    return [
        dict(id=f"j{i}", tenant="demo", skill="square", value=6 * index + i)
        for i in range(6)
    ]


def _live_switch(
    life: Life, token: str, workers: Workers, promote: Callable[[], Database]
) -> Database:
    """Keep the gateway, lease and verified response alive across writer loss."""
    owner = secrets.token_hex(16)
    epoch = life.acquire(owner, token, "embedded", 30)
    with ExitStack() as stack:
        sessions = {}
        for name, proc in workers.items():
            if not proc.stdout or not proc.stdin:
                raise RuntimeError("Missing worker pipe")
            sessions[name] = _attach(name, Channel(name, proc.stdout, proc.stdin))
            stack.enter_context(sessions[name].resources)
        target = None
        while task := life.claim(owner, epoch):
            life.authorize(owner, epoch, task)
            if not sessions[task["host"]].dispatch(task["skill"], task["value"]):
                raise RuntimeError("Invalid response")
            if target is None:
                target = promote()
                life = Life(target, "demo", "lab")
                life.renew(owner, epoch, 30)
            life.finish(owner, epoch, task, True)
        if target is None:
            raise RuntimeError("Missing work at switch")
        life.release(owner, epoch)
        return target


def _verify(db: Database, retried: bool) -> dict:
    life = Life(db, "demo", "lab")
    for i in range(2):
        life.submit(f"b{i}", _jobs(i))
    life.command("reviewer", "b" * 32, dict(op="life_reject", version=2))
    report = life.report()
    expected = dict(
        done=12,
        queued=0,
        running=0,
        failed=0,
        epoch=1 + int(retried),
        live=False,
        version=3,
        staged=True,
        pending=None,
        generation=1,
    )
    if any(report[k] != v for k, v in expected.items()) or len(report["events"]) != 3:
        raise RuntimeError("Unexpected recovered ledger")
    with db._transaction() as cur:
        cur.execute(
            "SELECT batch,id,host,attempt,losses FROM maple_lifecycle.jobs ORDER BY seq"
        )
        rows = cur.fetchall()
    for i, row in enumerate(rows):
        lost = int(retried and i == 0)
        if tuple(row) != (f"b{i//6}", f"j{i%6}", HOSTS[(i + lost) % 2], 1 + lost, lost):
            raise RuntimeError("Unexpected retry or placement")
    return report


def exercise(
    mode: str, provision: Callable[[], ContextManager[Workers]] = local_workers
) -> dict:
    """Run one disposable experiment. The optional trusted factory owns both pipes."""
    if os.name != "posix" or mode not in {"gateway", "writer", "combined"}:
        raise ValueError("Expected a POSIX recovery scenario")
    token = secrets.token_hex(32)
    with replica() as pair:
        life = _populate(pair.primary, token)
        with provision() as workers:
            if mode == "writer":
                start = monotonic()
                db = _live_switch(life, token, workers, pair.promote)
            else:
                old = gateway(pair.primary, token, workers, crash=True)
                start = monotonic()
                if (
                    old["epoch"] != 1
                    or old["lost"]["id"] != "j0"
                    or life.report()["running"] != 1
                ):
                    raise RuntimeError("Expected one outstanding response")
                db = pair.promote() if mode == "combined" else pair.primary
                new = gateway(db, token, workers)
                if (
                    new["epoch"] != 2
                    or new["completed"] != 12
                    or new["owner"] == old["owner"]
                ):
                    raise RuntimeError("Replacement gateway did not drain the queue")
                try:
                    Life(db, "demo", "lab").finish(
                        old["owner"], old["epoch"], old["lost"], True
                    )
                except RuntimeError as exc:
                    if str(exc) != "Expired lease or stale controller":
                        raise
                else:
                    raise RuntimeError("Accepted obsolete settlement")
            elapsed = round(monotonic() - start, 3)
            report = _verify(db, mode != "writer")
    return dict(
        mode=mode,
        promoted=mode != "gateway",
        epoch=report["epoch"],
        done=report["done"],
        retried=int(mode != "writer"),
        events=len(report["events"]),
        drain_seconds=elapsed,
    )


def main() -> None:
    for mode in ("gateway", "writer", "combined"):
        print(json.dumps(exercise(mode), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
