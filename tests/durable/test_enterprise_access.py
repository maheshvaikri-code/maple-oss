"""Workspace revocation and recovery using only the PostgreSQL authority."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable.coordination import Coordination, Entry
from maple.durable.db import Database, DurableError
from tests.durable import test_coordination

pytestmark = pytest.mark.durable
peers = test_coordination.peers


def test_committed_revocation_is_scoped_to_one_workspace(
    peers: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    owner, revoked = peers
    other = replace(revoked, workspace="lab-" + uuid4().hex)
    durable_db.grant(other.db.user, other.workspace, "worker", "coordination")
    memory = revoked.write("job", "private", expected=0)
    draft = owner.checkpoint("job", "draft", expected=0)
    assert revoked.work("job") == draft
    assert other.read("job") is None
    assert other.work("job") is None
    other.write("job", "separate", expected=0)

    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability=%s "
            "WHERE principal=%s AND workspace=%s "
            "AND role_name='worker' AND capability='coordination'",
            (uuid4().hex, revoked.db.user, revoked.workspace),
        )
        assert cur.rowcount == 1

    with pytest.raises(DurableError, match="FORBIDDEN"):
        revoked.read("job")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        revoked.work("job")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        revoked.write("job", "late", expected=1)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        revoked.checkpoint("new", "late", expected=0)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        owner.handoff("job", revoked.db.user, expected=1)

    assert other.read("job") == Entry(1, "separate", None)
    other.write("job", "updated", expected=1)
    assert other.read("job") == Entry(2, "updated", None)
    assert owner.read("job") == memory
    assert owner.work("job") == draft
    assert owner.work("new") is None


def test_successor_recovers_without_notice_and_history_records_logins(
    peers: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    original, successor = peers
    original.checkpoint("job", "draft", expected=0)
    original.handoff("job", successor.db.user, expected=1)

    # Discard the transfer response. A fresh client knows only the workspace and key.
    restarted = Coordination(successor.db, successor.workspace)
    recovered = restarted.work("job")
    assert recovered == Entry(2, "draft", successor.db.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        original.checkpoint("job", "late", expected=recovered.version)
    restarted.checkpoint("job", "reviewed", expected=recovered.version)
    assert original.work("job") == Entry(3, "reviewed", successor.db.user)

    with durable_db._transaction() as cur:
        cur.execute(
            "SELECT version, actor, owner FROM maple_v1.coordination_versions "
            "WHERE workspace=%s AND kind='work' AND item='job' ORDER BY version",
            (original.workspace,),
        )
        assert [tuple(row) for row in cur.fetchall()] == [
            (1, original.db.user, original.db.user),
            (2, original.db.user, successor.db.user),
            (3, successor.db.user, successor.db.user),
        ]
