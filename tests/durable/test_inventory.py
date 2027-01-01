"""Integration coverage for trusted workspace snapshots on isolated PostgreSQL."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any
from uuid import uuid4

import pytest

from maple.durable import _inventory
from maple.durable._inventory import inventory
from maple.durable.client import DurableClient
from maple.durable.coordination import install_coordination
from maple.durable.db import Database, DurableError
from maple.durable.exchange import install_exchange
from maple.durable.succession import install_succession

pytestmark = pytest.mark.durable


@pytest.fixture
def workspace(durable_db: Database) -> str:
    install_coordination(durable_db)
    install_succession(durable_db)
    install_exchange(durable_db)
    ws = uuid4().hex
    durable_db.grant(durable_db.user, ws, "operator")
    return ws


def test_requires_scope_and_direct_access(durable_db: Database, workspace: str) -> None:
    with pytest.raises(DurableError, match="FORBIDDEN"):
        inventory(durable_db, uuid4().hex)
    client = replace(durable_db, user="maple_test_client")
    durable_db.grant(client.user, workspace, "operator")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        inventory(client, workspace)


def test_missing_ledger_is_fatal(
    durable_db: Database, workspace: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = _inventory._QUERIES["mail"].replace("mail_requests", "missing_requests")
    monkeypatch.setitem(_inventory._QUERIES, "mail", query)
    with pytest.raises(DurableError, match="DATABASE_ERROR"):
        inventory(durable_db, workspace)


def _submit(db: Database, ws: str) -> str:
    db.grant(db.user, ws, "submitter")
    plan = [[{"name": "echo", "policy": "pure"}]]
    db.define(ws, "echo", "1", plan)
    receipt = DurableClient(db, ws).submit("k", "echo", "1", "private-data", plan)
    return str(receipt["run_id"])


def test_full_rows_are_scoped(durable_db: Database, workspace: str) -> None:
    db = durable_db
    run = _submit(db, workspace)
    before = inventory(db, workspace)
    assert {k: v[0] for k, v in before.items()} == {
        "grants": 2,
        "runs": 1,
        "tasks": 1,
        "events": 2,
        "definitions": 1,
        "capacity": 1,
        "mail": 0,
        "coordination": 0,
        "succession": 0,
    }
    assert all(re.fullmatch("[0-9a-f]{64}", value) for _, value in before.values())
    assert "private-data" not in repr(before) and run not in repr(before)
    _submit(db, uuid4().hex)
    assert inventory(db, workspace) == before
    with db._transaction() as cur:
        cur.execute("UPDATE maple_v1.tasks SET output='null' WHERE run_id=%s", (run,))
        cur.execute("UPDATE maple_v1.events SET reason='new' WHERE run_id=%s", (run,))
        cur.execute("UPDATE maple_v1.runs SET payload='123' WHERE run_id=%s", (run,))
    after = inventory(db, workspace)
    assert {k for k in before if before[k] != after[k]} == {"tasks", "events", "runs"}


def test_login_availability_and_timezone(durable_db: Database, workspace: str) -> None:
    db = durable_db
    _submit(db, workspace)
    login = "inventory_" + uuid4().hex
    with db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{login}" LOGIN')
        cur.execute(f"ALTER ROLE \"{login}\" SET timezone = 'Pacific/Auckland'")
        cur.execute(f'GRANT SELECT ON ALL TABLES IN SCHEMA maple_v1 TO "{login}"')
    db.grant(login, workspace, "operator")
    before = inventory(db, workspace)
    assert inventory(replace(db, user=login), workspace) == before
    with db._transaction() as cur:
        cur.execute(f'ALTER ROLE "{login}" NOLOGIN')
    after = inventory(db, workspace)
    assert before["grants"][0] == after["grants"][0] == 3
    assert {k for k in before if before[k] != after[k]} == {"grants"}


def test_snapshot_spans_concurrent_commit_and_batches(
    durable_db: Database, workspace: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = durable_db
    before = inventory(db, workspace)
    original = _inventory._digest

    def interleave(cur: Any, query: str, ws: str) -> tuple[int, str]:
        if query == _inventory._QUERIES["grants"]:
            cur.execute("SHOW transaction_read_only")
            assert cur.fetchone()[0] == "on"
            with db._transaction() as writer:
                writer.execute(
                    "INSERT INTO maple_v1.coordination_versions "
                    "(workspace,kind,item,version,actor,value) "
                    "SELECT %s,'memory','key',i,session_user,'true' "
                    "FROM generate_series(1,1025) AS i",
                    (ws,),
                )
        return original(cur, query, ws)

    with monkeypatch.context() as patch:
        patch.setattr(_inventory, "_digest", interleave)
        assert inventory(db, workspace) == before
    assert inventory(db, workspace)["coordination"][0] == 1025


def test_guarded_graph_checkpoint_and_audit_drift(
    durable_db: Database, workspace: str
) -> None:
    from tests.durable.test_guard_processes import _plan

    plan = _plan(workspace)
    client = replace(durable_db, user="maple_test_client")
    durable_db.grant(client.user, workspace, "submitter")
    initial = inventory(durable_db, workspace)
    plan.define(durable_db)
    defined = inventory(durable_db, workspace)
    assert defined["definitions"][0] == initial["definitions"][0] + 1
    plan.submit(client, "graph", {"amount": 10000})
    submitted = inventory(durable_db, workspace)
    assert submitted["runs"][0] == defined["runs"][0] + 1
    assert submitted["events"][0] == defined["events"][0] + 1
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET generation=generation+1 "
            "WHERE workspace=%s AND rid='graph'",
            (workspace,),
        )
    changed = inventory(durable_db, workspace)
    assert changed["runs"][0] == submitted["runs"][0]
    assert changed["runs"][1] != submitted["runs"][1]
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET checkpoint='null'::jsonb "
            "WHERE workspace=%s AND rid='graph' AND checkpoint IS NULL",
            (workspace,),
        )
    assert inventory(durable_db, workspace)["runs"] != changed["runs"]
