"""Workspace mailbox pressure through the PostgreSQL authority."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.coordination import install_coordination
from maple.durable.db import Database, DurableError
from maple.durable.evidence import capture, compare
from maple.durable.exchange import (
    Exchange,
    Status,
    _set_pending_limit,
    install_exchange,
)
from maple.durable.succession import install_succession

pytestmark = pytest.mark.durable


@pytest.fixture
def pair(durable_db: Database) -> tuple[Exchange, Exchange]:
    install_exchange(durable_db)
    ws = "quota-" + uuid4().hex

    def peer(user: str) -> Exchange:
        durable_db.grant(user, ws, "worker", "continuity_mail")
        return Exchange(replace(durable_db, user=user), ws)

    return peer("maple_test_client"), peer("maple_test_worker")


def test_existing_mail_and_replay_at_capacity(
    durable_db: Database, pair: tuple[Exchange, Exchange]
) -> None:
    sender, receiver = pair
    ws, target = sender.workspace, receiver.db.user
    first = sender.submit("a", target, 1)
    second = sender.submit("b", target, 2)
    _set_pending_limit(durable_db, ws, 1)
    install_exchange(durable_db)
    assert sender.submit("a", target, 1) == first
    with pytest.raises(DurableError, match="KEY_CONFLICT"):
        sender.submit("a", target, 3)
    with pytest.raises(DurableError, match="MAILBOX_FULL"):
        sender.db.call("exchange", ws, "submit", "c", target, "3")
    assert [req.request_id for req in receiver.pending()] == [first, second]
    receiver.reply(first, None)
    receiver.reply(first, None)
    with pytest.raises(DurableError, match="MAILBOX_FULL"):
        sender.submit("c", target, 3)
    receiver.reply(second, False)
    third = sender.submit("c", target, 4)
    assert sender.submit("a", target, 1) == first
    assert sender.status(first) == Status(True, None)
    assert sender.status(second) == Status(True, False)
    assert [req.request_id for req in receiver.pending()] == [third]
    _set_pending_limit(durable_db, ws, None)
    assert sender.submit("d", target, 5) != third


def test_owner_only_and_workspace_scoped(
    durable_db: Database, pair: tuple[Exchange, Exchange]
) -> None:
    sender, receiver = pair
    ws, target = sender.workspace, receiver.db.user
    for invalid in (0, -1, True, 2**31):
        with pytest.raises(DurableError, match="INVALID_OPERATION"):
            _set_pending_limit(durable_db, ws, invalid)
    _set_pending_limit(durable_db, ws, 1)
    sender.submit("a", target, 1)
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        _set_pending_limit(sender.db, ws, None)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with sender.db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.mail_limits SET pending_limit=NULL WHERE workspace=%s",
                (ws,),
            )
    with pytest.raises(DurableError, match="FORBIDDEN"):
        sender.submit("b", "absent", 1)
    with pytest.raises(DurableError, match="MAILBOX_FULL"):
        sender.submit("b", target, 1)
    other = "quota-" + uuid4().hex
    for peer in pair:
        durable_db.grant(peer.db.user, other, "worker", "continuity_mail")
    _set_pending_limit(durable_db, other, 1)
    assert Exchange(sender.db, other).submit("b", target, 1)


@pytest.mark.parametrize("replay", [True, False])
def test_one_slot_under_contention(
    durable_db: Database, pair: tuple[Exchange, Exchange], replay: bool
) -> None:
    _set_pending_limit(durable_db, pair[0].workspace, 1)
    barrier = Barrier(6, timeout=10)

    def send(i: int) -> str | None:
        actor = 0 if replay else i % 2
        barrier.wait()
        try:
            return pair[actor].submit(
                "same" if replay else str(i), pair[1 - actor].db.user, 1
            )
        except DurableError as exc:
            assert exc.code == "MAILBOX_FULL"
            return None

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(send, range(6)))
    pending = pair[0].pending() + pair[1].pending()
    assert len(pending) == 1
    assert results.count(pending[0].request_id) == (6 if replay else 1)


@pytest.mark.parametrize("isolation", ["REPEATABLE READ", "SERIALIZABLE"])
@pytest.mark.parametrize("enable_late", [False, True])
def test_stale_snapshot_cannot_overfill(
    durable_db: Database,
    pair: tuple[Exchange, Exchange],
    isolation: str,
    enable_late: bool,
) -> None:
    sender, receiver = pair
    ws, target = sender.workspace, receiver.db.user
    if not enable_late:
        _set_pending_limit(durable_db, ws, 1)
    with pytest.raises(DurableError, match="DATABASE_ERROR"):
        with sender.db._transaction() as cur:
            cur.execute(f"SET TRANSACTION ISOLATION LEVEL {isolation}")
            cur.execute("SELECT 1")
            if enable_late:
                _set_pending_limit(durable_db, ws, 1)
            winner = sender.submit("a", target, 1)
            cur.execute(
                "SELECT maple_v1.exchange(%s,'submit','b',%s,'2')", (ws, target)
            )
    assert [req.request_id for req in receiver.pending()] == [winner]
    with pytest.raises(DurableError, match="MAILBOX_FULL"):
        sender.submit("b", target, 2)


def test_config_only_drift_in_capacity_evidence(durable_db: Database) -> None:
    db = durable_db
    install_coordination(db)
    install_succession(db)
    install_exchange(db)
    ws = "quota-" + uuid4().hex
    db.grant(db.user, ws, "operator")
    baseline = capture(db, ws)
    assert json.loads(baseline)["categories"]["capacity"]["count"] == 0
    _set_pending_limit(db, "other-" + ws, 3)
    assert capture(db, ws) == baseline
    _set_pending_limit(db, ws, 1)
    reference = capture(db, ws)
    assert json.loads(reference)["categories"]["capacity"]["count"] == 1
    _set_pending_limit(db, ws, 2)
    assert compare(
        db, ws, reference, expected_sha256=hashlib.sha256(reference).hexdigest()
    ) == ("capacity",)
    _set_pending_limit(db, ws, None)
    assert capture(db, ws) == baseline
