"""Verify the resident process lifecycle over successive PostgreSQL submissions."""

from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest

from maple.durable import Database
from tools._studio_lifecycle import Life
from tools.studio_lifecycle import serve

pytestmark = pytest.mark.durable

HOST = dict(tenant="demo", skill="square", slots=1)
POLICY = dict(hosts=dict(east=HOST), quotas=dict(demo=1), attempts=2)
JOBS = [dict(id=f"j{i}", tenant="demo", skill="square", value=i) for i in range(3)]


@pytest.fixture
def pool(durable_db: Database) -> tuple[Life, str]:
    name = "lifecycle_" + uuid4().hex
    with closing(durable_db.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    life = Life(replace(durable_db, database=name), "demo", "lab")
    token = secrets.token_hex(32)
    life.install(POLICY, "local", token)
    return life, token


def decide(life: Life, action: str) -> None:
    version = life.report()["version"]
    life.command("author", "a" * 32, dict(op="life_" + action, version=version))
    life.command("reviewer", "b" * 32, dict(op="life_approve", version=version + 1))


def wait_for(life: Life, field: str, value: int) -> None:
    deadline = monotonic() + 8
    while monotonic() < deadline:
        if life.report()[field] == value:
            return
        sleep(0.03)
    pytest.fail(f"Timed out waiting for {field}")


def test_reuse_and_resume(pool: tuple[Life, str]) -> None:
    life, token = pool
    stop = Event()
    with ThreadPoolExecutor(1) as group:
        service = group.submit(serve, life, token, None, stop, 20)
        try:
            life.submit("first", JOBS)
            wait_for(life, "done", 3)
            decide(life, "pause")
            life.submit("second", JOBS)
            sleep(0.4)
            assert life.report()["queued"] == 3
            decide(life, "resume")
            wait_for(life, "done", 6)
        finally:
            stop.set()
        stats = service.result(timeout=5)
        assert stats["starts"] == 1 and stats["restarts"] == 0
        assert stats["active"] == 0


def test_revoked_controller_cannot_resume(pool: tuple[Life, str]) -> None:
    life, token = pool
    stop = Event()
    with ThreadPoolExecutor(1) as group:
        service = group.submit(serve, life, token, None, stop, 15)
        try:
            wait_for(life, "live", 1)
            decide(life, "revoke")
            life.submit("next", JOBS)
            with pytest.raises((RuntimeError, ValueError)):
                service.result(timeout=6)
            assert life.report()["done"] == 0
        finally:
            stop.set()
    fresh = secrets.token_hex(32)
    life.stage(fresh)
    decide(life, "rotate")
    with pytest.raises(ValueError):
        serve(life, token, None, Event(), 1)
    with ThreadPoolExecutor(1) as group:
        resumed = group.submit(serve, life, fresh, None, Event(), 2)
        wait_for(life, "done", 3)
        assert resumed.result(timeout=5)["starts"] == 1
