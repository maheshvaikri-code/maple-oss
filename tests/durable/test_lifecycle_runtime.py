"""Verify the resident process lifecycle over successive PostgreSQL submissions."""

from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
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
        assert not life.report()["live"]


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


def _assert_refused(path: Path) -> None:
    from tools.studio_lifecycle import _token

    for create in (True, False):
        with pytest.raises(ValueError, match="requires POSIX"):
            _token(path, create=create)
        assert not path.exists()


def test_non_posix_credential_refusal(tmp_path: Path) -> None:
    from unittest.mock import patch

    with patch("tools._studio_control_store.os") as platform:
        platform.name = "nt"
        _assert_refused(tmp_path / "pool")


def test_credential_files(tmp_path: Path) -> None:
    import os

    from tools.studio_lifecycle import _token

    path = tmp_path / "pool"
    tmp_path.chmod(0o700)
    if os.name != "posix":
        return _assert_refused(path)
    token = _token(path, create=True)
    assert (
        _token(path) == token
        and len(token) == 64
        and path.stat().st_mode & 0o777 == 0o600
    )
    with pytest.raises(FileExistsError):
        _token(path, create=True)
    path.chmod(0o644)
    with pytest.raises(ValueError):
        _token(path)
    path.chmod(0o600)
    os.link(path, tmp_path / "link")
    with pytest.raises(ValueError):
        _token(path)
