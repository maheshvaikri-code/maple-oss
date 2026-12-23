"""Two login identities, separate sessions, one disposable PostgreSQL authority."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.coordination import Coordination, Entry, install_coordination
from maple.durable.db import Database, DurableError

pytestmark = pytest.mark.durable


@pytest.fixture
def peers(durable_db: Database) -> tuple[Coordination, Coordination]:
    install_coordination(durable_db)
    ws = "lab-" + uuid4().hex
    first = replace(durable_db, user="maple_test_worker")
    second = replace(durable_db, user="maple_test_client")
    for peer in (first, second):
        durable_db.grant(peer.user, ws, "worker", "coordination")
    return Coordination(first, ws), Coordination(second, ws)


def test_workspace_and_successor_checks(
    peers: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, b = peers
    other = replace(b, workspace="other-" + uuid4().hex)
    durable_db.grant(other.db.user, other.workspace, "worker", "echo@1")
    durable_db.grant("maple_test_approver", other.workspace, "worker", "coordination")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        other.read("key")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        other.checkpoint("key", "forged", expected=0)
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        install_coordination(a.db)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with a.db._transaction() as cur:
            cur.execute("SELECT version FROM maple_v1.coordination_versions")
    original = a.checkpoint("key", "draft", expected=0)
    for target in ("maple_test_approver", a.db.user, "missing"):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            a.handoff("key", target, expected=1)
    assert b.work("key") == original


def test_handoff_fences_previous_owner_and_retains_versions(
    peers: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, b = peers
    assert a.work("job") is None
    assert a.checkpoint("job", ["draft"], expected=0) == Entry(1, ["draft"], a.db.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        b.handoff("job", a.db.user, expected=1)
    assert a.handoff("job", b.db.user, expected=1) == Entry(2, ["draft"], b.db.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        a.checkpoint("job", "late", expected=2)
    with pytest.raises(DurableError, match="STALE_VERSION"):
        b.checkpoint("job", "early", expected=1)
    b.checkpoint("job", "reviewed", expected=2)
    b.handoff("job", a.db.user, expected=3)
    with pytest.raises(DurableError, match="STALE_VERSION"):
        a.handoff("job", b.db.user, expected=1)
    install_coordination(durable_db)
    assert a.work("job") == Entry(4, "reviewed", a.db.user)
    with durable_db._transaction() as cur:
        cur.execute(
            "SELECT actor FROM maple_v1.coordination_versions "
            "WHERE workspace=%s ORDER BY version",
            (a.workspace,),
        )
        assert [row[0] for row in cur.fetchall()] == [
            a.db.user,
            a.db.user,
            b.db.user,
            b.db.user,
        ]


def test_competing_memory_writers(peers: tuple[Coordination, Coordination]) -> None:
    a, b = peers
    assert a.read("key") is None
    for expected in (0, 1):
        start = Barrier(2, timeout=10)

        def attempt(peer: Coordination) -> Entry | None:
            start.wait()
            try:
                return peer.write("key", peer.db.user, expected=expected)
            except DurableError as exc:
                assert exc.code == "STALE_VERSION"
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, peers))
        assert results.count(None) == 1
        winner = next(x for x in results if x is not None)
        assert winner.version == expected + 1
        assert winner == a.read("key") == b.read("key")
        assert b.work("key") is None


def test_bounds_enforced_on_direct_calls(
    peers: tuple[Coordination, Coordination],
) -> None:
    a, b = peers
    assert a.write("k", None, expected=0) == Entry(1, None, None)
    for key, expected, body in [
        ("k", "1", '"' + "x" * 65535 + '"'),
        ("k", "1", "[" * 34 + "0" + "]" * 34),
        ("k", "01", "1"),
        ("k" * 129, "0", "1"),
    ]:
        with pytest.raises(DurableError, match="INVALID"):
            a.db.call("coordinate", a.workspace, "write", key, expected, body, "")
    assert b.read("k") == Entry(1, None, None)


def test_successor_must_be_able_to_execute(
    peers: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, _ = peers
    original = a.checkpoint("k", "queued", expected=0)
    login = "coord_" + uuid4().hex
    with durable_db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{login}" LOGIN')
        cur.execute(
            "INSERT INTO maple_v1.grants VALUES (%s,%s,'worker','coordination')",
            (login, a.workspace),
        )
    with pytest.raises(DurableError, match="FORBIDDEN"):
        a.handoff("k", login, expected=1)
    assert a.work("k") == original
    durable_db.grant(login, a.workspace, "worker", "coordination")
    assert a.handoff("k", login, expected=1).owner == login


def test_checkpoint_and_transfer_share_one_fence(
    peers: tuple[Coordination, Coordination],
) -> None:
    a, b = peers
    a.checkpoint("k", "first", expected=0)
    start = Barrier(2, timeout=10)

    def advance(transfer: bool) -> Entry | None:
        start.wait()
        try:
            if transfer:
                return a.handoff("k", b.db.user, expected=1)
            return a.checkpoint("k", "second", expected=1)
        except DurableError as exc:
            assert exc.code == "STALE_VERSION"
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(advance, [True, False]))
    assert results.count(None) == 1
    assert b.work("k") == next(x for x in results if x is not None)
