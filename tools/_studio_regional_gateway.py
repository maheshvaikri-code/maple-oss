"""Fixed regional drill. A trusted supervisor supplies a private DB and pipe data."""

from __future__ import annotations

import secrets
from contextlib import ExitStack

from maple.durable import Database
from tools._studio_channel import Channel
from tools._studio_gateway import HOSTS, _acquire, local_workers
from tools._studio_leases import _owner
from tools._studio_lifecycle import Life, _credential
from tools._studio_residents import _attach
from tools.studio_recovery_drill import _jobs

_LOST = 5
_TOTAL = 12
_POLICY = dict(
    hosts={name: dict(tenant="demo", skill="square", slots=1) for name in HOSTS},
    quotas={"demo": 1},
    attempts=2,
)


def _submit(life: Life) -> None:
    for i in range(2):
        life.submit(f"b{i}", _jobs(i))


def seed(db: Database, token: str) -> None:
    """Install once and rotate to the supplied credential before starting work."""
    _credential(token)
    life = Life(db, "demo", "lab")
    life.install(_POLICY, "embedded", secrets.token_hex(32))
    life.stage(token)
    life.command("author", "a" * 32, dict(op="life_rotate", version=1))
    life.command("reviewer", "b" * 32, dict(op="life_approve", version=2))
    _submit(life)


def _task(i: int, retry: bool = False) -> dict:
    return dict(
        batch=f"b{i//6}",
        id=f"j{i%6}",
        skill="square",
        value=i,
        host=HOSTS[(i + retry) % 2],
        attempt=1 + retry,
    )


def _check(db: Database, token: str, owner: str | None, epoch: int) -> None:
    """Check the entire fixed queue before takeover and after replay, without a clock tick."""
    with db._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cur.execute(
            """SELECT owner,epoch,active,generation,version,expires=clock FROM maple_lifecycle.ledger
            WHERE tenant='demo' AND workspace='lab' AND binding='embedded'
            AND NOT paused AND NOT revoked AND pending IS NULL AND staged IS NULL"""
        )
        row = cur.fetchone()
        if (
            not row
            or tuple(row[:2]) != (owner, epoch)
            or not secrets.compare_digest(row[2], _credential(token))
        ):
            raise ValueError("Unexpected gateway identity or credential")
        if tuple(row[3:5]) != (2, 3) or (epoch == 2 and not row[5]):
            raise RuntimeError("Unexpected credential generation or lease")
        cur.execute("SELECT count(*) FROM maple_lifecycle.credentials")
        if cur.fetchone()[0] != 2:
            raise RuntimeError("Unexpected credential history")
        cur.execute(
            "SELECT version,action,actor FROM maple_lifecycle.events ORDER BY version LIMIT 4"
        )
        if [tuple(r) for r in cur.fetchall()] != [
            (1, "stage", "operator"),
            (2, "request_rotate", "a" * 32),
            (3, "approve_rotate", "b" * 32),
        ]:
            raise RuntimeError("Unexpected rotation audit")
        cur.execute("""SELECT batch,id,skill,value,host,attempt,losses,status
            FROM maple_lifecycle.jobs ORDER BY seq LIMIT 13""")
        rows = cur.fetchall()
        if len(rows) != _TOTAL:
            raise RuntimeError("Unexpected number of jobs")
        for i, record in enumerate(rows):
            retry = epoch == 2 and i == _LOST
            task = _task(i, retry)
            status = "done"
            if epoch == 0 or (epoch == 1 and i > _LOST):
                status = "queued"
                task.update(host=None, attempt=0)
            elif epoch == 1 and i == _LOST:
                status = "running"
            if tuple(record) != (*task.values(), int(retry), status):
                raise RuntimeError("Unexpected jobs or retry history")


def _run(life: Life, owner: str, epoch: int) -> dict:
    with local_workers() as workers, ExitStack() as stack:
        sessions = {}
        for name, proc in workers.items():
            if not proc.stdout or not proc.stdin:
                raise RuntimeError("Missing worker pipe")
            sessions[name] = _attach(name, Channel(name, proc.stdout, proc.stdin))
            stack.enter_context(sessions[name].resources)
        for i in range(0 if epoch == 1 else _LOST, _TOTAL):
            life.renew(owner, epoch, 5)
            task = life.claim(owner, epoch)
            if task is None or task != _task(i, epoch == 2 and i == _LOST):
                raise RuntimeError("Unexpected reservation")
            life.authorize(owner, epoch, task)
            if not sessions[task["host"]].dispatch(task["skill"], task["value"]):
                raise RuntimeError("Unverified worker response")
            if epoch == 1 and i == _LOST:
                return dict(owner=owner, epoch=epoch, reservation=task)
            life.finish(owner, epoch, task, True)
    _submit(life)
    life.release(owner, epoch)
    return dict(done=_TOTAL, retried=1, epoch=epoch)


def depart(db: Database, token: str) -> dict:
    """Settle five jobs and withdraw after verification of the sixth, without release."""
    _check(db, token, None, 0)
    life = Life(db, "demo", "lab")
    if life.policy() != _POLICY:
        raise RuntimeError("Unexpected placement policy")
    owner = secrets.token_hex(16)
    epoch = life.acquire(owner, token, "embedded", 5)
    if epoch != 1:
        raise RuntimeError("Unexpected source epoch")
    prior = _run(life, owner, epoch)
    _check(db, token, owner, epoch)
    return prior


def resume(db: Database, token: str, prior: dict) -> dict:
    """After expiry prove stale settlement denial, retry once, replay and drain."""
    if type(prior) is not dict or prior.keys() != {"owner", "epoch", "reservation"}:
        raise ValueError("Invalid transfer")
    _owner(prior["owner"])
    task = prior["reservation"]
    if (
        type(prior["epoch"]) is not int
        or prior["epoch"] != 1
        or type(task) is not dict
        or task != _task(_LOST)
        or type(task["attempt"]) is not int
        or type(task["value"]) is not int
    ):
        raise ValueError("Invalid outstanding reservation")
    _check(db, token, prior["owner"], 1)
    life = Life(db, "demo", "lab")
    if life.policy() != _POLICY:
        raise RuntimeError("Unexpected placement policy")
    owner = secrets.token_hex(16)
    epoch = _acquire(life, owner, token, 6)
    if epoch != 2 or owner == prior["owner"]:
        raise RuntimeError("Unexpected replacement epoch")
    try:
        life.finish(prior["owner"], prior["epoch"], task, True)
    except RuntimeError as exc:
        if str(exc) != "Expired lease or stale controller":
            raise
    else:
        raise RuntimeError("Accepted obsolete settlement")
    result = _run(life, owner, epoch)
    _check(db, token, owner, epoch)
    return result
