"""Operator-only projections and admission closure in a disposable Workspace lab."""

from __future__ import annotations

import hashlib
import secrets
from contextlib import contextmanager
from typing import Any, Iterator
from uuid import UUID

from maple.durable import Database
from tools import _workspace_engine as engine
from tools._workspace_enterprise import _active
from tools._workspace_pg import _load, _tenant
from tools._workspace_runtime import DATABASE, pending, submission
from tools._workspace_state import Conflict

# No changes to Core grants or durable outcomes. The trigger protects admission
# even if a second gateway predates this tool. Installed only in a new lab.
_SCHEMA = """
CREATE TABLE maple_workspace_v1.operators (
 tenant text PRIMARY KEY REFERENCES maple_workspace_v1.tenants,
 digest text UNIQUE NOT NULL,
 operator_id uuid UNIQUE NOT NULL DEFAULT gen_random_uuid());
CREATE TABLE maple_workspace_v1.closures (
 tenant text REFERENCES maple_workspace_v1.operators,
 submission text NOT NULL, incident text UNIQUE NOT NULL REFERENCES maple_v1.runs,
 revision bigint NOT NULL,
 state text NOT NULL CHECK(state IN ('failed','needs_reconciliation')),
 operator_id uuid NOT NULL REFERENCES maple_workspace_v1.operators(operator_id),
 closed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(tenant,submission));
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.closures FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.operators FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
CREATE FUNCTION maple_workspace_v1.guard_closed() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM maple_workspace_v1.closures
           WHERE tenant=NEW.tenant AND submission=NEW.request->>'runId') THEN
     RAISE EXCEPTION 'CLOSED_SUBMISSION';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER guard_closed BEFORE INSERT OR UPDATE ON maple_workspace_v1.pending
FOR EACH ROW EXECUTE FUNCTION maple_workspace_v1.guard_closed();
"""


def _private(db: Database) -> None:
    if db.user != "owner" or db.database != DATABASE or not db.unix_sock or db.host:
        raise PermissionError


class _Denied(Exception):
    """Avoid translating an authorization refusal into a database I/O error."""


@contextmanager
def _transaction(db: Database) -> Iterator[Any]:
    try:
        with db._transaction() as cur:
            yield cur
    except _Denied:
        raise PermissionError from None


def _policy(cur: Any) -> str | None:
    cur.execute("""SELECT model FROM maple_workspace_v1.runtime_policy
                   WHERE EXISTS (SELECT FROM maple_workspace_v1.identity_policy
                                 WHERE fingerprint='synthetic-keys')""")
    row = cur.fetchone()
    if not row:
        raise _Denied
    return None if row[0] == "offline" else row[0]


def _digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def provision(db: Database) -> dict[str, str]:
    """One-time enrollment before the launcher admits work."""
    _private(db)
    keys = {tenant: secrets.token_urlsafe(32) for tenant in ("red", "blue")}
    with _transaction(db) as cur:
        _policy(cur)
        cur.execute(
            "SELECT EXISTS(SELECT FROM maple_v1.runs) "
            "OR EXISTS(SELECT FROM maple_workspace_v1.pending)"
        )
        if cur.fetchone()[0]:
            raise Conflict
        cur.execute(_SCHEMA)
        for tenant, key in keys.items():
            cur.execute(
                "INSERT INTO maple_workspace_v1.operators(tenant,digest) "
                "VALUES (%s,%s)",
                (tenant, _digest(key)),
            )
    return keys


def _graph(cur: Any, incident: str, model: str | None) -> dict[str, Any]:
    cur.execute(
        """SELECT stage,name,state,generation FROM maple_v1.tasks
                   WHERE run_id=%s ORDER BY stage""",
        (incident,),
    )
    tasks = {
        index: (name, state, attempt) for index, name, state, attempt in cur.fetchall()
    }
    stages = []
    for index, group in enumerate(engine._plan(model)):
        step = group[0]
        name, state, attempt = tasks.get(index, (step["name"], "not_started", 0))
        if name != step["name"]:
            raise Conflict
        stages.append(
            dict(stage=name, policy=step["policy"], state=state, attempt=attempt)
        )
    cur.execute(
        """SELECT revision,kind,stage,generation FROM maple_v1.events
                   WHERE run_id=%s ORDER BY revision""",
        (incident,),
    )
    events = [
        engine._progress(dict(revision=r, kind=k, stage=s, generation=g))
        for r, k, s, g in cur.fetchall()
    ]
    return dict(stages=stages, events=events)


def operate(
    db: Database,
    tenant: str,
    key: str,
    incident: str | None = None,
    *,
    close_revision: int | None = None,
) -> dict[str, Any]:
    """List recent runs, inspect one or close only its exact terminal revision."""
    _private(db)
    _tenant(tenant)
    if incident is not None and str(UUID(incident)) != incident:
        raise ValueError
    if close_revision is not None and (
        not incident or type(close_revision) is not int or close_revision < 1
    ):
        raise ValueError
    with _transaction(db) as cur:
        model = _policy(cur)
        version = engine._version(db, model)
        cur.execute(
            "SELECT digest,operator_id::text FROM maple_workspace_v1.operators "
            "WHERE tenant=%s",
            (tenant,),
        )
        auth = cur.fetchone()
        if not auth or not secrets.compare_digest(auth[0], _digest(key)):
            raise _Denied
        ws, _ = _load(cur, tenant, lock=True)
        if incident is None:
            cur.execute(
                """SELECT r.run_id,r.revision,r.state,c.closed_at IS NOT NULL
                FROM maple_v1.runs r LEFT JOIN maple_workspace_v1.closures c
                ON c.incident=r.run_id AND c.tenant=r.workspace
                WHERE workspace=%s AND principal=session_user
                AND workflow='handbook' AND version=%s
                ORDER BY r.created_at DESC,r.run_id LIMIT 50""",
                (tenant, version),
            )
            return dict(
                tenant=tenant,
                runs=[
                    dict(incident=i, revision=r, state=s, closed=c)
                    for i, r, s, c in cur.fetchall()
                ],
            )
        cur.execute(
            """SELECT r.submission_key,r.revision,r.state,r.payload,d.plan
             FROM maple_v1.runs r JOIN maple_v1.definitions d
             USING(workspace,workflow,version)
             WHERE workspace=%s AND principal=session_user AND r.run_id=%s
             AND workflow='handbook' AND version=%s FOR UPDATE OF r""",
            (tenant, incident, version),
        )
        row = cur.fetchone()
        if not row or row[4] != engine._plan(model):
            raise Conflict
        run, revision, state, payload, _ = row
        graph = _graph(cur, incident, model)
        if close_revision is not None:
            entry = pending(cur, tenant)
            if (
                not entry
                or revision != close_revision
                or state not in ("failed", "needs_reconciliation")
                or _active(cur, tenant)
            ):
                raise Conflict
            actor, body = entry
            fields = {"runId", "threadId", "question", "document"}
            if (
                not isinstance(body, dict)
                or body.keys() not in (fields, fields | {"parentRunId"})
                or body["document"] != ""
                or body["runId"] != run
                or not isinstance(body["threadId"], str)
                or ("parentRunId" in body and not isinstance(body["parentRunId"], str))
            ):
                raise Conflict
            history = ws._items.get(body["threadId"], {}).get("runs", [])
            expected = submission(tenant, actor, body, history, model)
            if payload != expected:
                raise Conflict
            cur.execute(
                """INSERT INTO maple_workspace_v1.closures
                (tenant,submission,incident,revision,state,operator_id)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                (tenant, run, incident, revision, state, auth[1]),
            )
            cur.execute(
                """DELETE FROM maple_workspace_v1.pending
                WHERE tenant=%s AND actor=%s AND request->>'runId'=%s
                RETURNING tenant""",
                (tenant, actor, run),
            )
            if not cur.fetchone():
                raise Conflict
        cur.execute(
            """SELECT revision,state,operator_id::text,closed_at
                       FROM maple_workspace_v1.closures
                       WHERE tenant=%s AND incident=%s""",
            (tenant, incident),
        )
        receipt = cur.fetchone()
        return dict(
            tenant=tenant,
            incident=incident,
            revision=revision,
            state=state,
            closure=(
                None
                if not receipt
                else dict(
                    revision=receipt[0],
                    state=receipt[1],
                    operator=receipt[2],
                    at=receipt[3].isoformat(),
                )
            ),
            **graph,
        )
