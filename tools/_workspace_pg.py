"""Private synthetic team storage. The gateway authenticates identities (ADR 261)."""

import hashlib
import json
from typing import Any
from uuid import uuid4

from maple.durable import Database, DurableError
from tools._workspace_state import (
    _MAX_RUNS,
    _MAX_THREADS,
    Conflict,
    Workspace,
    _decision,
    _item,
    _validate,
)

# JSON preserves thread insertion order for Workspace._snapshot. Bound even the
# fully expanded 50 threads of 8 turns each (UTF-8, including JSON escapes).
_INSTALL = """
CREATE SCHEMA IF NOT EXISTS maple_workspace_v1;
REVOKE ALL ON SCHEMA maple_workspace_v1 FROM PUBLIC;
CREATE TABLE IF NOT EXISTS maple_workspace_v1.tenants (
    tenant text PRIMARY KEY CHECK (tenant IN ('red', 'blue')),
    items json NOT NULL DEFAULT '{}' CHECK (octet_length(items::text) <= 5000000),
    traces json NOT NULL DEFAULT '{}' CHECK (octet_length(traces::text) <= 8192),
    seq bigint NOT NULL DEFAULT 0 CHECK (seq >= 0)
);
INSERT INTO maple_workspace_v1.tenants (tenant) VALUES ('red'), ('blue')
    ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS maple_workspace_v1.events (
    tenant text NOT NULL REFERENCES maple_workspace_v1.tenants,
    seq bigint NOT NULL CHECK (seq > 0),
    actor text NOT NULL,
    action text NOT NULL,
    revision bigint NOT NULL CHECK (revision > 0),
    at_ms bigint NOT NULL DEFAULT floor(extract(epoch FROM clock_timestamp()) * 1000),
    trace text NOT NULL CHECK (trace ~ '^[0-9a-f]{32}$'),
    draft_sha256 text NOT NULL CHECK (draft_sha256 ~ '^[0-9a-f]{64}$'),
    latency_ms bigint NOT NULL CHECK (latency_ms >= 0),
    prompt_tokens bigint CHECK (prompt_tokens >= 0),
    completion_tokens bigint CHECK (completion_tokens >= 0),
    cost_nusd bigint CHECK (cost_nusd >= 0),
    model boolean NOT NULL,
    PRIMARY KEY (tenant, seq),
    UNIQUE (tenant, trace, revision),
    CHECK ((actor IN ('alice','bob') AND action IN ('turn','submit'))
        OR (actor = 'robin' AND action IN ('approve','reject')))
);
ALTER TABLE maple_workspace_v1.events ADD COLUMN IF NOT EXISTS model_id text
    CHECK (model AND model_id IN ('qwen3-8b','qwen3-1.7b') OR model_id IS NULL);
CREATE OR REPLACE FUNCTION maple_workspace_v1.immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'AUDIT_IMMUTABLE';
END;
$$;
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.events FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
"""
_STATS = ("latencyMs", "promptTokens", "completionTokens", "costNusd", "model")
_FIELDS = ("seq", "actor", "action", "revision", "at", "trace", *_STATS)
_DECISION = dict(
    latencyMs=0, promptTokens=None, completionTokens=None, costNusd=None, model=False
)


def _tenant(name: str) -> None:
    if name not in ("red", "blue"):
        raise PermissionError("unknown tenant")


def _role(actor: str) -> str:
    if actor in ("alice", "bob"):
        return "author"
    if actor == "robin":
        return "reviewer"
    raise PermissionError("unknown actor")


def _load(
    cur: Any, tenant: str, *, lock: bool = False
) -> tuple[Workspace, dict[str, str]]:
    cur.execute(
        (
            "SELECT items, traces FROM maple_workspace_v1.tenants "
            "WHERE tenant=%s FOR UPDATE"
            if lock
            else "SELECT items, traces FROM maple_workspace_v1.tenants WHERE tenant=%s"
        ),
        (tenant,),
    )
    row = cur.fetchone()
    if not row:
        raise DurableError("MISSING_TENANT")
    ws = Workspace()
    ws._items, traces = row
    try:
        if (
            not isinstance(ws._items, dict)
            or not isinstance(traces, dict)
            or traces.keys() != ws._items.keys()
        ):
            raise ValueError("invalid tenant")
        _validate(ws._items)
    except ValueError as exc:
        raise DurableError("INVALID_WORKSPACE") from exc
    return ws, traces


def _retry(
    ws: Workspace, thread: str, run: str, question: str, parent: str | None
) -> dict[str, Any] | None:
    for key, row in ws._items.items():
        for index, original in enumerate(row["runs"]):
            if original["runId"] != run:
                continue
            previous = row["runs"][index - 1]["runId"] if index else None
            if key != thread or original["question"] != question or previous != parent:
                raise Conflict("run already exists")
            return _item(key, row, index)
    return None


def _preflight(
    ws: Workspace, thread: str, run: str, question: str, parent: str | None
) -> dict[str, Any] | None:
    original = _retry(ws, thread, run, question, parent)
    if original:
        return original
    current = ws._items.get(thread)
    if current is None:
        if parent is not None:
            raise Conflict("missing parent")
        if len(ws._items) >= _MAX_THREADS:
            raise OverflowError("workspace full")
    elif (
        current["status"] not in ("draft", "miss")
        or parent != current["runs"][-1]["runId"]
    ):
        raise Conflict("unavailable parent")
    elif len(current["runs"]) >= _MAX_RUNS:
        raise OverflowError("thread full")
    return None


def _save(
    cur: Any,
    tenant: str,
    ws: Workspace,
    traces: dict[str, str],
    thread: str,
    actor: str,
    action: str,
    stats: dict[str, Any],
) -> None:
    _validate(ws._items)
    if "modelId" in stats and (
        not stats.get("model") or stats["modelId"] not in ("qwen3-8b", "qwen3-1.7b")
    ):
        raise ValueError("invalid model")
    if stats.keys() - {"modelId"} != set(_STATS) or type(stats["model"]) is not bool:
        raise ValueError("invalid telemetry")
    for key in _STATS[:-1]:
        value = stats[key]
        if value is None and key != "latencyMs":
            continue
        if type(value) is not int or not 0 <= value < 2**63:
            raise ValueError("invalid metric")
    row = ws._items[thread]
    trace = traces.setdefault(thread, uuid4().hex)
    digest = hashlib.sha256(row["draft"].encode()).hexdigest()
    cur.execute(
        """UPDATE maple_workspace_v1.tenants
           SET items=%s, traces=%s, seq=seq+1 WHERE tenant=%s RETURNING seq""",
        (json.dumps(ws._items, ensure_ascii=False), json.dumps(traces), tenant),
    )
    seq = cur.fetchone()[0]
    cur.execute(
        """INSERT INTO maple_workspace_v1.events
           (tenant,seq,actor,action,revision,trace,draft_sha256,latency_ms,
            prompt_tokens,completion_tokens,cost_nusd,model,model_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            tenant,
            seq,
            actor,
            action,
            row["revision"],
            trace,
            digest,
            *(stats[key] for key in _STATS),
            stats.get("modelId"),
        ),
    )


class TeamStore:
    """Thread-safe. Each mutation locks a single tenant until evidence commits."""

    def __init__(self, db: Database) -> None:
        if not db.unix_sock or db.host:
            raise DurableError("PRIVATE_SOCKET_REQUIRED")
        self._db = db

    def install(self) -> None:
        """Explicitly bootstrap the dedicated lab schema, once per launch."""
        with self._db._transaction() as cur:
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute("SELECT pg_advisory_xact_lock(481261)")
            cur.execute(_INSTALL)

    def state(self, tenant: str, role: str) -> dict[str, Any]:
        _tenant(tenant)
        if role not in ("author", "reviewer"):
            raise PermissionError("unknown role")
        with self._db._transaction() as cur:
            ws, _ = _load(cur, tenant)
            return ws.state(role)

    def replay(
        self, tenant: str, thread: str, run: str, question: str, parent: str | None
    ) -> dict[str, Any] | None:
        """Check a parsed turn before inference. Recheck under lock at commit."""
        _tenant(tenant)
        with self._db._transaction() as cur:
            ws, _ = _load(cur, tenant)
            return _preflight(ws, thread, run, question, parent)

    def create(
        self,
        tenant: str,
        actor: str,
        thread: str,
        run: str,
        question: str,
        draft: str,
        source: str,
        parent: str | None,
        stats: dict[str, Any],
    ) -> dict[str, Any]:
        _tenant(tenant)
        if _role(actor) != "author":
            raise PermissionError("author required")
        with self._db._transaction() as cur:
            ws, traces = _load(cur, tenant, lock=True)
            original = _retry(ws, thread, run, question, parent)
            if original:
                return original
            item = ws.create("author", thread, run, question, draft, source, parent)
            _save(cur, tenant, ws, traces, thread, actor, "turn", stats)
            return item

    def decide(self, tenant: str, actor: str, body: dict[str, Any]) -> dict[str, Any]:
        _tenant(tenant)
        role = _role(actor)
        # PermissionError is an OSError. Reject wrong roles before DB error mapping.
        _decision(role, body)
        with self._db._transaction() as cur:
            ws, traces = _load(cur, tenant, lock=True)
            if self._db.database == "maple_workspace_runtime":
                from tools._workspace_runtime import pending

                active = pending(cur, tenant)
                if active and active[1]["threadId"] == body["threadId"]:
                    raise Conflict
            state = ws.decide(role, body)
            _save(
                cur,
                tenant,
                ws,
                traces,
                body["threadId"],
                actor,
                body["action"],
                _DECISION,
            )
            return state

    def report(self, tenant: str) -> list[dict[str, Any]]:
        """Expose only the last 100 content-free events, newest first."""
        _tenant(tenant)
        with self._db._transaction() as cur:
            cur.execute(
                """SELECT seq, actor, action, revision, at_ms, trace, latency_ms,
                          prompt_tokens, completion_tokens, cost_nusd, model, model_id
                   FROM maple_workspace_v1.events WHERE tenant=%s
                   ORDER BY seq DESC LIMIT 100""",
                (tenant,),
            )
            result = []
            for row in cur.fetchall():
                event = dict(zip(_FIELDS, row[:-1], strict=True))
                if row[-1] is not None:
                    event["modelId"] = row[-1]
                result.append(event)
            return result
