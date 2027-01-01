"""Compare production authority with separately retained workspace evidence."""

from __future__ import annotations

import hashlib
import os
from dataclasses import replace
from typing import Any
from unittest.mock import Mock

import pytest

from maple.durable import Database, DurableError, _inventory
from maple.durable.coordination import install_coordination
from maple.durable.evidence import capture, compare
from maple.durable.exchange import install_exchange
from maple.durable.graph_runtime import install_dispatch
from maple.durable.registry import Registry
from maple.durable.succession import install_succession
from tests import test_production_gate, test_studio_shared
from tests.studio_graph_runtime_lab import _invoice
from tools._production_gate import control, install

cluster = test_studio_shared.cluster
owner = test_production_gate.owner
pytestmark = pytest.mark.durable


def prepare(db: Database, ws: str) -> None:
    install_coordination(db)
    install_exchange(db)
    install_succession(db)
    db.grant(db.user, ws, "operator")


def test_release_and_audit_are_in_cutover_evidence(owner: Database) -> None:
    item = test_production_gate.FIRST
    ws = item.workspace
    prepare(owner, ws)
    prior = capture(owner, ws)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        capture(replace(owner, user="sender"), ws)
    operator = replace(owner, user="publisher")
    control(operator, item, "propose", 0)
    assert capture(owner, ws) != prior
    Registry(replace(owner, user="runner"), ws).register("node", [item.capability])
    control(replace(owner, user="reviewer"), item, "approve", 1)
    reference = capture(owner, ws)
    pin = hashlib.sha256(reference).hexdigest()
    assert b"publisher" not in reference and b"reviewer" not in reference

    def changed() -> tuple[str, ...]:
        return compare(owner, ws, reference, expected_sha256=pin)

    assert not changed()
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.production_history SET actor='other' "
            "WHERE workspace=%s AND revision=1",
            (ws,),
        )
    assert changed() == ("events",)
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.production_history SET actor='publisher' "
            "WHERE workspace=%s AND revision=1",
            (ws,),
        )
        cur.execute(
            "UPDATE maple_v1.production_releases SET revision=12 WHERE workspace=%s",
            (ws,),
        )
    assert changed() == ("definitions",)
    control(operator, item, "pause", 12)
    assert changed() == ("definitions", "events")


def test_enrollment_scoped_and_trigger_required(request: pytest.FixtureRequest) -> None:
    # Exercise the admission checks even on hosts without private Unix sockets.
    cursor = Mock()
    cursor.fetchone.side_effect = [(True, True, True), None]
    assert not _inventory._enrolled(cursor, "other")
    cursor.fetchone.side_effect = [(True, True, True), (1,), None]
    with pytest.raises(DurableError, match="INVALID_ADMISSION"):
        _inventory._enrolled(cursor, "first")
    if os.name != "posix":
        return
    cluster = request.getfixturevalue("cluster")
    cluster.install()
    install_dispatch(cluster)
    prepare(cluster, "first")
    cluster.grant(cluster.user, "other", "operator")
    baseline = capture(cluster, "first")
    other = capture(cluster, "other")
    install(cluster, "first")
    assert capture(cluster, "first") != baseline
    assert capture(cluster, "other") == other
    with cluster._transaction() as cur:
        cur.execute("ALTER TABLE maple_v1.guard_runs DISABLE TRIGGER production_admit")
    with pytest.raises(DurableError, match="INVALID_ADMISSION"):
        capture(cluster, "first")
    assert capture(cluster, "other") == other
    install(cluster, "first")
    _invoice("first").define(cluster)
    assert capture(cluster, "first") != baseline


def test_partial_install_and_changed_routine(owner: Database) -> None:
    ws = test_production_gate.WS
    prepare(owner, ws)
    prior = capture(owner, ws)
    with owner._transaction() as cur:
        cur.execute(
            "ALTER FUNCTION maple_v1.production_admit() SET statement_timeout='3s'"
        )
    assert compare(
        owner, ws, prior, expected_sha256=hashlib.sha256(prior).hexdigest()
    ) == ("definitions",)
    with owner._transaction() as cur:
        cur.execute(
            "ALTER TABLE maple_v1.production_history RENAME TO unavailable_history"
        )
    with pytest.raises(DurableError, match="INVALID_ADMISSION"):
        capture(owner, ws)


def test_decision_during_snapshot_is_not_partially_visible(
    owner: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = test_production_gate.FIRST
    ws = item.workspace
    prepare(owner, ws)
    before = capture(owner, ws)
    original = _inventory._digest

    def interleave(cur: Any, query: str, workspace: str) -> tuple[int, str]:
        result = original(cur, query, workspace)
        if query == _inventory._RELEASE_QUERIES["definitions"]:
            control(replace(owner, user="publisher"), item, "propose", 0)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(_inventory, "_digest", interleave)
        assert capture(owner, ws) == before
    assert compare(
        owner, ws, before, expected_sha256=hashlib.sha256(before).hexdigest()
    ) == ("definitions", "events")


@pytest.mark.parametrize(
    "routine", ["production_login(text,text)", "production_summary(text,text,text)"]
)
def test_operations_routines_in_inventory(owner: Database, routine: str) -> None:
    ws = test_production_gate.FIRST.workspace
    prepare(owner, ws)
    original = capture(owner, ws)
    with owner._transaction() as cur:
        cur.execute(f"ALTER FUNCTION maple_v1.{routine} SET statement_timeout='3s'")
    assert compare(
        owner, ws, original, expected_sha256=hashlib.sha256(original).hexdigest()
    ) == ("definitions",)
    with owner._transaction() as cur:
        cur.execute(f"ALTER FUNCTION maple_v1.{routine} RENAME TO missing_helper")
    with pytest.raises(DurableError, match="INVALID_ADMISSION"):
        capture(owner, ws)
