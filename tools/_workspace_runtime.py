"""Persistent admission for the dedicated Phase 50 lab. Caller holds tenant lock."""

from __future__ import annotations

import json
from typing import Any

from maple.durable import Database, DurableError
from maple.durable.client import encode
from tools import _workspace_engine as engine
from tools._workspace_nodes import handlers
from tools._workspace_state import Conflict

DATABASE = "maple_workspace_runtime"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS maple_workspace_v1.runtime_policy (
    singleton boolean PRIMARY KEY CHECK(singleton), model text NOT NULL);
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.runtime_policy FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
CREATE TABLE IF NOT EXISTS maple_workspace_v1.pending (
    tenant text PRIMARY KEY REFERENCES maple_workspace_v1.tenants,
    actor text NOT NULL CHECK(actor IN ('alice','bob')), request json NOT NULL);
"""


def configure(db: Database, model: str | None, initialize: bool = False) -> None:
    if db.database != DATABASE or not db.unix_sock or db.host:
        raise DurableError("PRIVATE_LAB_REQUIRED")
    with db._transaction() as cur:
        if initialize:
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute("SELECT pg_advisory_xact_lock(501263)")
            cur.execute(_SCHEMA)
            cur.execute(
                """INSERT INTO maple_workspace_v1.runtime_policy
                VALUES (true,%s) ON CONFLICT DO NOTHING""",
                (model or "offline",),
            )
        cur.execute("SELECT model FROM maple_workspace_v1.runtime_policy")
        if cur.fetchone()[0] != (model or "offline"):
            raise ValueError("Runtime policy mismatch")
    if initialize:
        engine.install(db, model)


def pending(cur: Any, tenant: str) -> tuple[str, dict[str, Any]] | None:
    cur.execute(
        "SELECT actor,request FROM maple_workspace_v1.pending WHERE tenant=%s",
        (tenant,),
    )
    row = cur.fetchone()
    return (row[0], row[1]) if row else None


def reserve(
    cur: Any,
    tenant: str,
    actor: str,
    body: dict[str, Any],
    history: list[dict[str, str]],
    model: str | None,
) -> dict[str, Any]:
    existing = pending(cur, tenant)
    if existing and existing != (actor, body):
        raise Conflict
    payload = submission(tenant, actor, body, history, model)
    if not existing:
        cur.execute(
            "INSERT INTO maple_workspace_v1.pending VALUES (%s,%s,%s)",
            (tenant, actor, json.dumps(body)),
        )
    return payload


def submission(
    tenant: str,
    actor: str,
    body: dict[str, Any],
    history: list[dict[str, str]],
    model: str | None,
) -> dict[str, Any]:
    """Rebuild the exact durable input for both admission and incident checks."""
    payload = dict(
        tenant=tenant,
        actor=actor,
        thread=body["threadId"],
        run=body["runId"],
        parent=body.get("parentRunId"),
        question=body["question"],
        history=history,
        model=model,
    )
    # Validate without any retrieval or inference before pinning the submission.
    handlers(tenant, model)["router"](payload, {}, "")
    encode(payload)
    return payload
