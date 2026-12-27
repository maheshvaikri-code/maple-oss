"""Private fleet journal invariants across independent SQLite connections."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from tools._studio_control_store import Store

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Private POSIX directory")
AUTHOR = "a" * 32
REVIEWER = "b" * 32
REQUEST = {"op": "request"}
WARN = {"queue": "warning"}
M = 60_000


@pytest.fixture
def path(tmp_path: Path) -> Path:
    tmp_path.chmod(0o700)
    return tmp_path / "control.db"


def journal(path: Path) -> Store:
    return Store(path, "acme", "supply", ["east", "west"])


def request(db: Store, now: int) -> dict:
    db.command("east", "author", AUTHOR, REQUEST, now)
    pending = db.read(now)["clusters"][0]["pending"]
    assert pending["expires"] == now + 5 * M
    return {"op": "approve", "id": pending["id"]}


def test_private_file(path: Path) -> None:
    path.parent.chmod(0o755)
    with pytest.raises(ValueError):
        journal(path)
    assert not path.exists()
    path.parent.chmod(0o700)
    db = journal(path)
    assert path.stat().st_mode & 0o777 == 0o600
    link = path.with_suffix(".link")
    link.symlink_to(path)
    with pytest.raises(ValueError):
        journal(link)
    path.chmod(0o640)
    with pytest.raises(ValueError):
        db.read(0)
    path.chmod(0o600)
    os.link(path, path.with_suffix(".hard"))
    with pytest.raises(ValueError):
        db.read(0)


def test_sidecar(path: Path) -> None:
    db = journal(path)
    Path(str(path) + "-journal").symlink_to(path)
    with pytest.raises(ValueError):
        db.read(1)


def test_scope(path: Path) -> None:
    db = journal(path)
    for args in [
        ("other", "supply", ["east", "west"]),
        ("acme", "other", ["east", "west"]),
        ("acme", "supply", ["west"]),
    ]:
        with pytest.raises(ValueError):
            Store(path, *args)
    with pytest.raises(ValueError):
        Store(path, "acme", "supply", ["east", "west"], scope="other directory")
    with pytest.raises(ValueError):
        db.record("north", {"at": 0}, WARN, 0)
    assert not db.read(0)["events"]


def test_transitions_restart_and_reminders(path: Path) -> None:
    db = journal(path)
    db.record("east", {"at": 0}, WARN, 0)
    db.record("east", {"at": M}, WARN, M)
    db.record("east", {"at": 5 * M}, {"queue": "unknown"}, 5 * M)
    snapshot = journal(path).read(6 * M)
    assert snapshot["clusters"][0]["open"] == [
        dict(code="queue", since=0, severity="warning")
    ]
    assert len(snapshot["outbox"]) == 1
    assert not snapshot["clusters"][1]["open"]
    db.record("east", {"at": 6 * M}, WARN, 6 * M)
    db.record("east", {"at": 6 * M + 1}, {}, 6 * M + 1)
    db.record("east", {"at": 6 * M}, WARN, 6 * M + 1)
    db.record("west", {"at": 1}, WARN, 1)
    state = journal(path).read(6 * M + 1)
    assert [r["status"] for r in state["outbox"]] == [
        "warning",
        "resolved",
        "reminder",
        "warning",
    ]
    assert len({r["id"] for r in state["outbox"]}) == 4
    assert not state["clusters"][0]["open"]
    assert state["clusters"][1]["open"]


def test_decision_boundaries(path: Path) -> None:
    db = journal(path)
    with pytest.raises(ValueError):
        db.command("east", "author", AUTHOR, REQUEST, 0)
    db.record("east", {"at": 0}, WARN, 0)
    body = request(db, 0)
    before = db.read(0)
    for role, member, cmd in [
        ("author", AUTHOR, REQUEST),
        ("author", AUTHOR, body),
        ("reader", REVIEWER, body),
        ("reviewer", AUTHOR, body),
        ("reviewer", REVIEWER, dict(body, extra=True)),
        ("reviewer", REVIEWER, dict(body, id=[])),
        ("reviewer", "", body),
    ]:
        with pytest.raises(ValueError):
            db.command("east", role, member, cmd, 0)
    assert db.read(0) == before
    db.command("east", "reviewer", REVIEWER, dict(body, op="reject"), 1)
    with pytest.raises(ValueError):
        db.command("east", "reviewer", REVIEWER, body, 1)
    body = request(db, M)
    for now in [6 * M, M]:
        with pytest.raises(ValueError):
            journal(path).command("east", "reviewer", REVIEWER, body, now)
    assert db.read(M)["at"] == 6 * M
    assert [r["status"] for r in db.read(M)["events"]][:4] == [
        "expired",
        "requested",
        "rejected",
        "requested",
    ]


def test_pause_and_critical_bypass(path: Path) -> None:
    db = journal(path)
    db.record("east", {"at": 0}, WARN, 0)
    body = request(db, 0)
    journal(path).command("east", "reviewer", REVIEWER, body, M)
    with pytest.raises(ValueError):
        db.command("east", "reviewer", REVIEWER, body, M)
    with pytest.raises(ValueError):
        db.command("east", "author", AUTHOR, REQUEST, M)
    db.record("east", {"at": 6 * M}, dict(WARN, runtime="critical"), 6 * M)
    state = journal(path).read(6 * M)
    assert state["clusters"][0]["muted_until"] == 16 * M
    assert [r["status"] for r in state["outbox"]] == ["critical", "warning"]
    db.record("east", {"at": 16 * M}, dict(WARN, runtime="critical"), 16 * M)
    assert db.read(16 * M)["outbox"][0]["status"] == "reminder"


def test_new_episode_invalidates_decision(path: Path) -> None:
    db = journal(path)
    db.record("east", {"at": 0}, WARN, 0)
    body = request(db, 0)
    db.record("east", {"at": 1}, {}, 1)
    db.record("east", {"at": 2}, WARN, 2)
    with pytest.raises(ValueError):
        db.command("east", "reviewer", REVIEWER, body, 2)
    assert db.read(2)["events"][1]["status"] == "cancelled"


def test_retention(path: Path) -> None:
    db = journal(path)
    for i in range(202):
        db.record("east", {"at": i * M}, WARN if i % 2 else {}, i * M)
    db.record("east", {"at": 201 * M + 1}, WARN, 201 * M + 1)
    state = db.read(1441 * M)
    assert len(state["events"]) == len(state["outbox"]) == 200
    assert state["clusters"][0]["points"] == [{"at": i * M} for i in range(2, 201)] + [
        {"at": 201 * M + 1}
    ]


def test_concurrent_record_and_approval(path: Path) -> None:
    barrier = Barrier(2)

    def sample(_: int) -> None:
        db = journal(path)
        barrier.wait(timeout=5)
        db.record("east", {"at": 0}, WARN, 0)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(sample, range(2)))
        db = journal(path)
        assert len(db.read(0)["outbox"]) == 1
        body = request(db, 0)

        def approve(_: int) -> bool:
            other = journal(path)
            barrier.wait(timeout=5)
            try:
                other.command("east", "reviewer", REVIEWER, body, 1)
                return True
            except ValueError:
                return False

        assert sum(pool.map(approve, range(2))) == 1
    assert db.read(1)["events"][0]["status"] == "approved"


def test_bad_schema_and_payload(path: Path) -> None:
    import sqlite3
    from contextlib import closing

    db = journal(path)
    db.record("east", {"at": 0}, WARN, 0)
    with closing(sqlite3.connect(path)) as raw:
        with raw:
            raw.execute("UPDATE points SET payload='[]'")
        with pytest.raises(ValueError):
            db.read(0)
        with raw:
            raw.execute("CREATE TABLE unexpected (id INTEGER)")
        with pytest.raises(ValueError):
            journal(path)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE events SET cluster='north'",
        "UPDATE outbox SET cluster='north'",
        "UPDATE outbox SET id='secret'",
        "UPDATE events SET code='private payload'",
        "UPDATE outbox SET status='approved'",
        "UPDATE pending SET id='invalid'",
        "UPDATE incidents SET code='invalid code'",
        "UPDATE incidents SET sent='later'",
        "UPDATE clusters SET muted=-1",
        'UPDATE points SET payload=\'{"at":0,"at":0}\'',
    ],
)
def test_malformed_journal_is_not_projected(path: Path, statement: str) -> None:
    import sqlite3
    from contextlib import closing

    db = journal(path)
    db.record("east", {"at": 0}, WARN, 0)
    request(db, 0)
    with closing(sqlite3.connect(path)) as raw, raw:
        assert raw.execute(statement).rowcount
    with pytest.raises(ValueError):
        db.read(0)


def test_oversize_incident_set_blocks_update(path: Path) -> None:
    import sqlite3
    from contextlib import closing

    db = journal(path)
    with closing(sqlite3.connect(path)) as raw, raw:
        raw.executemany(
            "INSERT INTO incidents VALUES ('east',?,'warning',0,0)",
            [(letter,) for letter in "abcdefghijklmnopq"],
        )
    with pytest.raises(ValueError):
        db.record("east", {"at": 1}, {}, 1)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE pending SET author=''",
        "UPDATE pending SET expires=9999999",
        "UPDATE pending SET expires=0",
        "DELETE FROM incidents",
    ],
)
def test_malformed_pending_decision_fails_closed(path: Path, statement: str) -> None:
    import sqlite3
    from contextlib import closing

    db = journal(path)
    db.record("east", {"at": 0}, WARN, 0)
    approve = request(db, 0)
    with closing(sqlite3.connect(path)) as raw:
        with raw:
            assert raw.execute(statement).rowcount
        with pytest.raises(ValueError):
            db.command("east", "reviewer", REVIEWER, approve, 0)
        assert raw.execute("SELECT max(muted) FROM clusters").fetchone() == (0,)
