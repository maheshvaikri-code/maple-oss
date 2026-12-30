"""Private, disposable PostgreSQL checks for the time-travel journal."""

from __future__ import annotations

import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterator
from unittest.mock import patch
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError
from maple.timetravel import _scenario
from maple.timetravel._store import Journal
from tests.studio_lab import _cluster


@pytest.fixture
def db() -> Iterator[Database]:
    if (
        os.name != "posix"
        or sys.version_info < (3, 11)
        or os.geteuid() == 0
        or not shutil.which("initdb")
    ):
        pytest.skip("Requires unprivileged POSIX, Python 3.11+ and PostgreSQL")
    pytest.importorskip("pg8000")
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute("CREATE DATABASE maple_time_travel")
        yield replace(owner, database="maple_time_travel")


def seed(journal: Journal) -> dict[str, Any]:
    journal.install()
    prior: dict[str, Any] = {}
    frames = []
    for stage in _scenario.STAGES:
        prior = _scenario.step(stage, prior, _scenario.DEFAULTS)
        frames.append(dict(stage=stage, state=prior))
    return journal.capture(str(uuid4()), frames, _scenario.DEFAULTS.copy())


def test_reject_non_lab_before_connect(tmp_path: Path) -> None:
    owner = Database("owner", "maple_time_travel", unix_sock=str(tmp_path / "missing"))
    for db in [
        replace(owner, database="other"),
        replace(owner, user="other"),
        replace(owner, host="localhost"),
        replace(owner, unix_sock=None),
    ]:
        with pytest.raises(ValueError):
            Journal(db, "red")
    with pytest.raises(ValueError):
        Journal(owner, "other")


def test_reject_unsafe_socket(db: Database, tmp_path: Path) -> None:
    owner = replace(db, unix_sock=str(tmp_path / "missing"))
    with pytest.raises(DurableError, match="UNSAFE_SOCKET"):
        Journal(owner, "red").install()


def test_isolation_detached_replay_and_capture(db: Database) -> None:
    red, blue = Journal(db, "red"), Journal(db, "blue")
    original = seed(red)
    uid = original["id"]
    blue.install()
    assert blue.history() == []
    with pytest.raises(LookupError):
        blue.get(uid)
    with pytest.raises(LookupError):
        blue.branch(uid, original["digest"], 0, {"days": 2}, str(uuid4()))
    with pytest.raises(RuntimeError):
        seed(red)
    with pytest.raises(ValueError):
        red.capture(uid, original["frames"][:-1], original["settings"])
    inconsistent = red.get(uid)
    inconsistent["frames"][0]["state"]["days"] = 4
    with pytest.raises(ValueError):
        red.capture(uid, inconsistent["frames"], inconsistent["settings"])
    with pytest.raises(ValueError):
        red.get(uid.replace("-", ""))
    with patch.object(_scenario, "fork", side_effect=AssertionError), patch.object(
        _scenario, "step", side_effect=AssertionError
    ):
        assert red.capture(uid, original["frames"], original["settings"]) == original
        for i, frame in enumerate(original["frames"]):
            result = Journal(db, "red").replay(uid, i)
            assert result == frame
            result["state"].clear()
        for index in (-1, True, 4):
            with pytest.raises(ValueError):
                red.replay(uid, index)
        assert red.history() == [original]


def test_concurrent_branch_retry_and_failure_atomicity(db: Database) -> None:
    journal = Journal(db, "red")
    original = seed(journal)
    uid, digest, key = original["id"], original["digest"], str(uuid4())
    with pytest.raises(RuntimeError):
        journal.branch(uid, "0" * 64, 1, {"days": 2}, key)
    for change in ({"days": True}, {"days": 1.0}, {"tool": "send"}):
        with pytest.raises(ValueError):
            journal.branch(uid, digest, 1, change, key)
    with patch.object(_scenario, "fork", side_effect=RuntimeError):
        with pytest.raises(RuntimeError):
            journal.branch(uid, digest, 1, {"days": 2}, key)
    assert journal.history() == [original]

    # Exercise rollback after PostgreSQL has accepted the insert but before
    # the transaction commits. The same key must remain available for retry.
    append = Journal._append

    def interrupt(*args: Any, **kwargs: Any) -> None:
        append(*args, **kwargs)
        raise RuntimeError("interrupted after insert")

    with patch.object(Journal, "_append", interrupt):
        with pytest.raises(RuntimeError, match="interrupted after insert"):
            journal.branch(uid, digest, 1, {"days": 2, "agent": "speed"}, key)
    assert journal.history() == [original]

    def submit(_: int) -> dict[str, Any]:
        return journal.branch(uid, digest, 1, {"days": 2, "agent": "speed"}, key)

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(submit, range(6)))
    branch = results[0]
    assert results == [branch] * 6
    assert branch["frames"][:2] == original["frames"][:2]
    assert branch["review"] == "required"
    with patch.object(_scenario, "fork", side_effect=AssertionError):
        assert (
            journal.branch(uid, digest, 1, {"agent": "speed", "days": 2}, key) == branch
        )
        for changes in (
            {"days": 2.0, "agent": "speed"},
            {"days": True, "agent": "speed"},
        ):
            with pytest.raises(ValueError):
                journal.branch(uid, digest, 1, changes, key)
        with pytest.raises(RuntimeError):
            journal.branch(uid, digest, 0, {"agent": "speed", "days": 2}, key)
        with pytest.raises(RuntimeError):
            journal.branch(uid, digest, 1, {"days": 3}, key)
    assert journal.history() == [original, branch]


def test_capacity_and_ancestry(db: Database) -> None:
    journal = Journal(db, "red")
    root = seed(journal)
    source = root
    for i in range(32):
        key = str(uuid4())
        parent = source
        changes = {"model": "detailed" if i % 2 == 0 else "brief"}
        source = journal.branch(parent["id"], parent["digest"], 2, changes, key)
        assert source["parent"] == parent["id"]
        assert source["frames"][:3] == parent["frames"][:3]
    assert journal.branch(parent["id"], parent["digest"], 2, changes, key) == source
    with pytest.raises(RuntimeError):
        journal.branch(root["id"], root["digest"], 0, {"days": 1}, str(uuid4()))
    assert len(journal.history()) == 33
    assert journal.get(root["id"]) == root


def test_append_only_and_integrity(db: Database) -> None:
    journal = Journal(db, "red")
    root = seed(journal)
    branch = journal.branch(
        root["id"], root["digest"], 1, {"agent": "speed"}, str(uuid4())
    )
    corrupt = "UPDATE travel_v1.runs SET digest=repeat('0',64) WHERE slot=0"
    with pytest.raises(DurableError):
        with db._transaction() as cur:
            cur.execute(corrupt)
    assert journal.get(branch["id"]) == branch
    # Simulate corruption below the append-only guard in this disposable cluster.
    with db._transaction() as cur:
        cur.execute("SET LOCAL session_replication_role = replica")
        cur.execute(corrupt)
    with pytest.raises(RuntimeError):
        journal.replay(branch["id"], 2)
    with pytest.raises(RuntimeError):
        journal.branch(branch["id"], branch["digest"], 0, {"days": 1}, str(uuid4()))
