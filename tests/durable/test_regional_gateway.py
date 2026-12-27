"""Synthetic regional gateway handoff on an isolated PostgreSQL pair."""

from __future__ import annotations

import json
import os
import secrets
from typing import Iterator

import pytest

from maple.durable import Database
from tools._studio_lifecycle import Life
from tools._studio_regional_gateway import depart, resume, seed
from tools._studio_replica import _snapshot, replica

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1" or os.name != "posix",
        reason="opt in to disposable PostgreSQL 17",
    ),
]


@pytest.fixture
def pool() -> Iterator[tuple[Database, str]]:
    with replica() as pair:
        token = secrets.token_hex(32)
        seed(pair.primary, token)
        yield pair.primary, token


def test_handoff_rejects_wrong_or_replayed_reservations(
    pool: tuple[Database, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db, token = pool
    life = Life(db, "demo", "lab")
    prior = json.loads(json.dumps(depart(db, token)))
    assert token not in json.dumps(prior)
    assert set(prior) == {"owner", "epoch", "reservation"}
    report = life.report()
    assert (report["running"], report["done"], report["queued"]) == (1, 5, 6)
    before = _snapshot(db)
    for wrong in (
        {},
        dict(prior, owner=secrets.token_hex(16)),
        dict(prior, epoch=True),
        dict(prior, reservation=dict(prior["reservation"], attempt=True)),
        dict(prior, reservation=dict(prior["reservation"], value=9)),
    ):
        with pytest.raises(ValueError):
            resume(db, token, wrong)
        assert _snapshot(db) == before
    with pytest.raises(ValueError):
        resume(db, secrets.token_hex(32), prior)
    finish = Life.finish
    denied = []

    def observe(self: Life, owner: str, epoch: int, task: dict, ok: bool) -> None:
        if owner == prior["owner"]:
            assert epoch == 1 and task == prior["reservation"] and ok
            current = self.report()
            assert current["epoch"] == 2 and current["live"]
            with pytest.raises(RuntimeError, match="stale controller") as failure:
                finish(self, owner, epoch, task, ok)
            denied.append(owner)
            raise failure.value
        finish(self, owner, epoch, task, ok)

    monkeypatch.setattr(Life, "finish", observe)
    assert resume(db, token, prior) == {"done": 12, "retried": 1, "epoch": 2}
    report = life.report()
    assert denied == [prior["owner"]]
    assert report["generation"] == 2 and not report["live"]
    assert report["done"] == 12 and len(report["events"]) == 3
    with db._transaction() as cur:
        cur.execute(
            "SELECT batch,id,attempt,losses FROM maple_lifecycle.jobs WHERE attempt<>1 OR losses<>0"
        )
        assert [tuple(r) for r in cur.fetchall()] == [("b0", "j5", 2, 1)]
    with pytest.raises(ValueError):
        resume(db, token, prior)
    assert life.report() == report


def test_no_unexpected_work_or_audit(pool: tuple[Database, str]) -> None:
    db, token = pool
    with db._transaction() as cur:
        cur.execute("UPDATE maple_lifecycle.jobs SET value=99 WHERE seq=1")
    with pytest.raises(RuntimeError, match="jobs"):
        depart(db, token)
    with db._transaction() as cur:
        cur.execute("UPDATE maple_lifecycle.jobs SET value=0 WHERE seq=1")
        cur.execute("UPDATE maple_lifecycle.events SET actor='other' WHERE version=1")
    with pytest.raises(RuntimeError, match="audit"):
        depart(db, token)
    assert Life(db, "demo", "lab").report()["epoch"] == 0
