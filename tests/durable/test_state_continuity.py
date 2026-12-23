"""A grant change and three fresh processes, without a broker or shared RAM."""

from __future__ import annotations

import multiprocessing
import os
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Callable
from uuid import uuid4

import pytest

from maple.durable.context import SharedContext
from maple.durable.coordination import Coordination, Entry, install_coordination
from maple.durable.db import Database, DurableError
from maple.durable.exchange import Exchange, install_exchange
from maple.durable.succession import (
    Succession,
    configure_successor,
    install_succession,
)

pytestmark = pytest.mark.durable
_FIRST = "maple_test_worker"
_NEXT = "maple_test_client"
_REQUEST = {"checkpoint": "case7"}


def _start(db: Database, workspace: str) -> None:
    agent = Coordination(db, workspace)
    context = SharedContext(agent, "support")
    context.append("turn1", "user", "Check delivery", expected=0)
    context.remember("channel", "warehouse", expected=0)
    agent.checkpoint("case7", {"step": "review"}, expected=0)
    # Simulate a lost acknowledgement by discarding the committed receipt.
    Exchange(db, workspace).submit("request7", _NEXT, _REQUEST)


def _resume(db: Database, workspace: str) -> None:
    successor = Succession(db, workspace)
    assert successor.recover() == ["case7"]
    assert successor.recover() == []
    agent = Coordination(db, workspace)
    assert agent.work("case7") == Entry(2, {"step": "review"}, db.user)
    context = SharedContext(agent, "support")
    assert context.recall("channel") == Entry(1, "warehouse", None)
    history = context.read()
    assert history is not None
    assert history.value == [
        {"turn_id": "turn1", "role": "user", "text": "Check delivery"}
    ]
    inbox = Exchange(db, workspace)
    (request,) = inbox.pending()
    assert request.payload == _REQUEST
    context.append("turn2", "assistant", "Reviewed", expected=history.version)
    agent.checkpoint("case7", {"step": "complete"}, expected=2)
    inbox.reply(request.request_id, {"revision": 3})


def _return(db: Database, workspace: str) -> None:
    # Revoked for coordination only. The separate mail grant remains active.
    with pytest.raises(DurableError, match="FORBIDDEN"):
        Coordination(db, workspace).work("case7")
    sender = Exchange(db, workspace)
    receipt = sender.submit("request7", _NEXT, _REQUEST)
    status = sender.status(receipt)
    assert status.replied and status.result == {"revision": 3}


def _run(target: Callable[[Database, str], None], db: Database, ws: str) -> None:
    child = multiprocessing.get_context("spawn").Process(target=target, args=(db, ws))
    child.start()
    try:
        child.join(timeout=30)
        assert child.exitcode == 0
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=5)
        child.close()


def _prepare(owner: Database) -> str:
    install_coordination(owner)
    install_succession(owner)
    install_exchange(owner)
    ws = "continuity-" + uuid4().hex
    for user in (_FIRST, _NEXT):
        for capability in ("coordination", "continuity_mail"):
            owner.grant(user, ws, "worker", capability)
    first = replace(owner, user=_FIRST)
    second = replace(owner, user=_NEXT)
    _run(_start, first, ws)
    configure_successor(owner, ws, "case7", _FIRST, _NEXT)
    assert Succession(second, ws).recover() == []
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability=%s WHERE principal=%s "
            "AND workspace=%s AND role_name='worker' AND capability='coordination'",
            (uuid4().hex, _FIRST, ws),
        )
        assert cur.rowcount == 1
    return ws


def test_recover_context_assignment_and_lost_receipt(durable_db: Database) -> None:
    ws = _prepare(durable_db)
    first = replace(durable_db, user=_FIRST)
    second = replace(durable_db, user=_NEXT)
    _run(_resume, second, ws)
    _run(_return, first, ws)
    assert not Exchange(second, ws).pending()
    assert Coordination(second, ws).work("case7") == Entry(
        3, {"step": "complete"}, _NEXT
    )


@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="requires private PostgreSQL 17 binaries",
)
def test_cold_restore_preserves_grants_pending_mail_and_succession() -> None:
    from tools.durable_restore_drill import _command, _server

    lab = Path(tempfile.mkdtemp(prefix="maple-continuity-", dir="/tmp"))
    source, restored = lab / "source", lab / "restored"
    _command(
        "initdb",
        "-D",
        str(source),
        "-U",
        "owner",
        "-E",
        "UTF8",
        "--auth-local=trust",
        "--auth-host=reject",
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    with _server(source) as owner:
        owner.install()
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE maple_test_worker LOGIN")
            cur.execute("CREATE ROLE maple_test_client LOGIN")
        ws = _prepare(owner)
        inbox = Exchange(replace(owner, user=_NEXT), ws)
        (pending,) = inbox.pending()
        saved_id = pending.request_id

    # Offline synthetic cluster only. The old writer remains stopped.
    shutil.copytree(source, restored)
    with _server(restored) as copy:
        first = replace(copy, user=_FIRST)
        second = replace(copy, user=_NEXT)
        assert not (source / "postmaster.pid").exists()
        with pytest.raises(DurableError, match="FORBIDDEN"):
            Coordination(first, ws).work("case7")
        (pending,) = Exchange(second, ws).pending()
        assert pending.request_id == saved_id
        assert pending.payload == _REQUEST
        assert Coordination(second, ws).work("case7") == Entry(
            1, {"step": "review"}, _FIRST
        )
        _run(_resume, second, ws)
        _run(_return, first, ws)
        assert Exchange(first, ws).status(saved_id).replied
