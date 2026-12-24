"""Exercise request recovery and authorization against isolated PostgreSQL."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from typing import Tuple
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from maple.durable.exchange import Exchange, Request, Status, install_exchange

pytestmark = pytest.mark.durable
Peers = Tuple[Exchange, Exchange, Exchange]


@pytest.fixture
def peers(durable_db: Database) -> Peers:
    install_exchange(durable_db)
    ws = "mail-" + uuid4().hex

    def participant(name: str) -> Exchange:
        durable_db.grant(name, ws, "worker", "continuity_mail")
        return Exchange(replace(durable_db, user=name), ws)

    return (
        participant("maple_test_client"),
        participant("maple_test_worker"),
        participant("maple_test_approver"),
    )


def test_only_participants_can_act(peers: Peers, durable_db: Database) -> None:
    sender, recipient, other = peers
    rid = sender.submit("one", recipient.db.user, "private")
    assert other.pending() == sender.pending() == ()
    for peer in (sender, other):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            peer.reply(rid, "forged")
    for peer in (recipient, other):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            peer.status(rid)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with other.db._transaction() as cur:
            cur.execute("SELECT payload FROM maple_v1.mail_requests")
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        install_exchange(other.db)
    assert sender.status(rid) == Status(False, None)
    assert recipient.pending() == (Request(rid, sender.db.user, "private"),)


def test_grants_checked_on_replay_and_poll(peers: Peers, durable_db: Database) -> None:
    sender, recipient, other = peers
    rid = sender.submit("one", recipient.db.user, "private")
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability='echo@1' "
            "WHERE workspace=%s AND principal=%s",
            (sender.workspace, recipient.db.user),
        )
    with pytest.raises(DurableError, match="FORBIDDEN"):
        recipient.pending()
    with pytest.raises(DurableError, match="FORBIDDEN"):
        recipient.reply(rid, "forged")
    for target in (recipient.db.user, sender.db.user, "absent"):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            sender.submit("one", target, "private")
    assert sender.status(rid) == Status(False, None)
    assert other.pending() == ()


def test_recovery_and_conflicts(peers: Peers, durable_db: Database) -> None:
    sender, recipient, other = peers
    payload = {"x": 1, "y": "雪"}
    rid = sender.submit("job:1", recipient.db.user, payload)
    install_exchange(durable_db)
    recipient = Exchange(recipient.db, recipient.workspace)
    assert recipient.pending() == (Request(rid, sender.db.user, payload),)
    assert (
        sender.submit("job:1", recipient.db.user, dict(reversed(list(payload.items()))))
        == rid
    )
    with pytest.raises(DurableError, match="KEY_CONFLICT"):
        sender.submit("job:1", recipient.db.user, {})
    with pytest.raises(DurableError, match="KEY_CONFLICT"):
        sender.submit("job:1", other.db.user, payload)
    recipient.reply(rid, None)
    recipient.reply(rid, None)
    with pytest.raises(DurableError, match="REPLY_CONFLICT"):
        recipient.reply(rid, False)
    assert other.pending() == recipient.pending() == ()
    sender = Exchange(sender.db, sender.workspace)
    assert sender.submit("job:1", recipient.db.user, payload) == rid
    assert sender.status(rid) == Status(True, None)
    assert other.submit("job:1", recipient.db.user, payload) != rid


def test_concurrent_submission_and_reply(peers: Peers) -> None:
    sender, recipient, _ = peers
    barrier = Barrier(2, timeout=10)

    def submit(_: int) -> str:
        barrier.wait()
        return sender.submit("key", recipient.db.user, 42)

    def reply(value: int) -> int | None:
        barrier.wait()
        try:
            recipient.reply(rid, value)
        except DurableError as exc:
            assert exc.code == "REPLY_CONFLICT"
            return None
        return value

    with ThreadPoolExecutor(max_workers=2) as pool:
        rid, duplicate = pool.map(submit, [1, 2])
        assert rid == duplicate
        results = list(pool.map(reply, [1, 2]))
    assert results.count(None) == 1
    assert sender.status(rid) == Status(True, next(x for x in results if x is not None))


def test_direct_sql_bounds_and_drain(peers: Peers) -> None:
    sender, recipient, _ = peers
    for key, body in [
        ("k" * 129, "0"),
        ("k", '"' + "x" * 65535 + '"'),
        ("k", "[" * 34 + "0" + "]" * 34),
    ]:
        with pytest.raises(DurableError, match="INVALID"):
            sender.db.call(
                "exchange", sender.workspace, "submit", key, recipient.db.user, body
            )
    assert recipient.pending() == ()
    ids = [sender.submit(str(i), recipient.db.user, i) for i in range(33)]
    with pytest.raises(DurableError, match="INVALID_JSON"):
        recipient.db.call("exchange", recipient.workspace, "reply", ids[0], "", "1e999")
    assert [r.request_id for r in recipient.pending()] == ids[:32]
    recipient.reply(ids[0], True)
    assert [r.request_id for r in recipient.pending()] == ids[1:]


def test_revoked_sender_cannot_recover(peers: Peers, durable_db: Database) -> None:
    sender, recipient, _ = peers
    rid = sender.submit("key", recipient.db.user, 10)
    recipient.reply(rid, 20)
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability='echo@1' "
            "WHERE workspace=%s AND principal=%s",
            (sender.workspace, sender.db.user),
        )
    with pytest.raises(DurableError, match="FORBIDDEN"):
        sender.status(rid)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        sender.submit("key", recipient.db.user, 10)
    durable_db.grant(sender.db.user, sender.workspace, "worker", "continuity_mail")
    assert sender.status(rid) == Status(True, 20)


def test_same_logins_and_key_in_two_workspaces(
    peers: Peers, durable_db: Database
) -> None:
    sender, recipient, _ = peers
    ws = "mail-" + uuid4().hex
    for peer in (sender, recipient):
        durable_db.grant(peer.db.user, ws, "worker", "continuity_mail")
    second_sender = Exchange(sender.db, ws)
    second_recipient = Exchange(recipient.db, ws)
    first = sender.submit("one", recipient.db.user, 1)
    assert second_recipient.pending() == ()
    second = second_sender.submit("one", recipient.db.user, 2)
    assert first != second
    assert recipient.pending() == (Request(first, sender.db.user, 1),)
    assert second_recipient.pending() == (Request(second, sender.db.user, 2),)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        second_recipient.reply(first, 42)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        second_sender.status(first)
    assert sender.status(first) == Status(False, None)
    assert second_sender.status(second) == Status(False, None)


@pytest.mark.parametrize("operation", ["status", "reply"])
@pytest.mark.parametrize("direct", [False, True])
def test_malformed_request_id(peers: Peers, operation: str, direct: bool) -> None:
    sender, recipient, _ = peers
    rid = sender.submit("one", recipient.db.user, 1)
    peer = sender if operation == "status" else recipient
    for malformed in (
        "-" * 36,
        "A" + rid[1:],
        rid[:14] + "1" + rid[15:],
        rid[:19] + "c" + rid[20:],
    ):
        with pytest.raises(DurableError, match="INVALID_OPERATION"):
            if direct:
                peer.db.call("exchange", peer.workspace, operation, malformed, "", "1")
            elif operation == "status":
                peer.status(malformed)
            else:
                peer.reply(malformed, 1)
    assert sender.status(rid) == Status(False, None)
