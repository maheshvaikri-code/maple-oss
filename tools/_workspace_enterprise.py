"""Private specialist workflow, policy and retention for ADR 262."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic, time
from typing import Any
from uuid import uuid4

from maple.durable import Database, DurableError
from tools import _workspace_agents as agents
from tools import _workspace_runtime as runtime_lab
from tools._workspace_agui import _identifier, _question
from tools._workspace_pg import TeamStore, _load, _preflight, _role, _save, _tenant
from tools._workspace_state import Conflict, Workspace
from tools._workspace_team import Reader, Team

_AGENTS = ("router", "researcher", "evaluator")
_PRICE = 100
_MAX = 8192
_DAYS = 30
_INSTALL = """
CREATE TABLE IF NOT EXISTS maple_workspace_v1.identity_policy (
 singleton boolean PRIMARY KEY CHECK(singleton), fingerprint text NOT NULL);
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.identity_policy FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
CREATE TABLE IF NOT EXISTS maple_workspace_v1.budgets (
 tenant text REFERENCES maple_workspace_v1.tenants, revision bigint NOT NULL,
 tokens integer NOT NULL CHECK(tokens BETWEEN 0 AND 10000000),
 cost bigint NOT NULL CHECK(cost BETWEEN 0 AND 3000000000),
 changed timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant,revision));
INSERT INTO maple_workspace_v1.budgets(tenant,revision,tokens,cost)
 SELECT tenant,1,1000000,300000000 FROM maple_workspace_v1.tenants
 ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS maple_workspace_v1.jobs (
 tenant text PRIMARY KEY REFERENCES maple_workspace_v1.tenants,
 lease text NOT NULL, thread text NOT NULL, run text NOT NULL,
 agent text NOT NULL, expires timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS maple_workspace_v1.runs (
 tenant text REFERENCES maple_workspace_v1.tenants, run text NOT NULL,
 digest text NOT NULL, steps json NOT NULL, PRIMARY KEY(tenant,run));
CREATE TABLE IF NOT EXISTS maple_workspace_v1.archives (
 tenant text REFERENCES maple_workspace_v1.tenants, trace text NOT NULL,
 actor text NOT NULL, archived boolean NOT NULL,
 seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 changed timestamptz NOT NULL DEFAULT now());
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.budgets FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.runs FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
ON maple_workspace_v1.archives FOR EACH STATEMENT
EXECUTE FUNCTION maple_workspace_v1.immutable();
"""


def _policy(cur: Any, tenant: str) -> dict[str, Any]:
    cur.execute(
        """SELECT revision,tokens,cost FROM maple_workspace_v1.budgets
        WHERE tenant=%s ORDER BY revision DESC LIMIT 1""",
        (tenant,),
    )
    row = cur.fetchone()
    if not row:
        raise DurableError("MISSING_POLICY")
    used = dict.fromkeys(_AGENTS, 0)
    failed = 0
    cur.execute("SELECT steps FROM maple_workspace_v1.runs WHERE tenant=%s", (tenant,))
    for (steps,) in cur.fetchall():
        for step in steps:
            used[step["agent"]] += step["tokens"]
        failed += int(not steps[-1]["passed"])
    return dict(
        revision=row[0],
        tokens=row[1],
        costNusd=row[2],
        used=used,
        spentNusd=sum(used.values()) * _PRICE,
        failed=failed,
    )


def _active(cur: Any, tenant: str) -> list[dict[str, str]]:
    cur.execute(
        """SELECT thread,run,agent FROM maple_workspace_v1.jobs
        WHERE tenant=%s AND expires>clock_timestamp()""",
        (tenant,),
    )
    return [dict(threadId=t, runId=r, agent=a) for t, r, a in cur.fetchall()]


def _snapshot(
    cur: Any, tenant: str, actor: str, ws: Workspace, traces: dict[str, str]
) -> dict[str, Any]:
    role = _role(actor)
    state = ws.state(role)
    cur.execute(
        "SELECT run,steps FROM maple_workspace_v1.runs WHERE tenant=%s", (tenant,)
    )
    steps = dict(cur.fetchall())
    cur.execute(
        """SELECT trace,at_ms FROM maple_workspace_v1.events
        WHERE tenant=%s AND action='approve'""",
        (tenant,),
    )
    deadline = (time() - _DAYS * 86400) * 1000
    archived = {trace: at <= deadline for trace, at in cur.fetchall()}
    cur.execute(
        """SELECT DISTINCT ON (trace) trace,archived FROM maple_workspace_v1.archives
        WHERE tenant=%s ORDER BY trace,seq DESC""",
        (tenant,),
    )
    archived.update(cur.fetchall())
    for item in state["items"]:
        item["steps"] = steps[item["runId"]]
        item["archived"] = archived.get(traces[item["threadId"]], False)
    return dict(
        state,
        tenant=tenant,
        actor=actor,
        archiveDays=_DAYS,
        activity=_active(cur, tenant) if role == "author" else [],
    )


@dataclass(frozen=True)
class Enterprise(Team):
    port: int | None
    runtime: bool = False

    @classmethod
    def open_lab(
        cls,
        initialize: bool,
        port: int | None,
        *,
        runtime: bool = False,
        model: str | None = None,
    ) -> Enterprise:
        db = Database.from_env()
        name = runtime_lab.DATABASE if runtime else "maple_workspace_enterprise"
        if (runtime and port is not None) or (not runtime and model is not None):
            raise ValueError
        if db.database != name or db.host or not db.unix_sock:
            raise DurableError("PRIVATE_LAB_REQUIRED")
        store = TeamStore(db)
        if initialize:
            store.install()
            with db._transaction() as cur:
                cur.execute("SET LOCAL search_path=pg_catalog")
                cur.execute("SELECT pg_advisory_xact_lock(491262)")
                cur.execute(_INSTALL)
        with db._transaction() as cur:
            for tenant in ("red", "blue"):
                _policy(cur, tenant)
        if runtime:
            runtime_lab.configure(db, model, initialize)
        return cls(store, model, None, port, runtime)

    def bind(self, fingerprint: str) -> None:
        """The first listener pins login mode and assignments across restarts."""
        with self.store._db._transaction() as cur:
            cur.execute(
                """INSERT INTO maple_workspace_v1.identity_policy
                VALUES (true,%s) ON CONFLICT DO NOTHING""",
                (fingerprint,),
            )
            cur.execute("SELECT fingerprint FROM maple_workspace_v1.identity_policy")
            if cur.fetchone()[0] != fingerprint:
                raise ValueError("Gateway identity policy mismatch")

    def read(
        self, tenant: str, actor: str, decision: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        _tenant(tenant)
        role = _role(actor)
        if decision is not None:
            self.store.decide(tenant, actor, decision)
        with self.store._db._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            ws, traces = _load(cur, tenant)
            result = _snapshot(cur, tenant, actor, ws, traces)
            if self.runtime:
                entry = runtime_lab.pending(cur, tenant)
                result["runtime"] = dict(
                    model=self.model,
                    pending=entry[1] if entry and entry[0] == actor else None,
                )
        result["tools"] = (
            (["handbook.lookup"] if self.runtime else agents.catalog(self.port))
            if role == "author"
            else []
        )
        return result

    def archive(self, tenant: str, actor: str, body: dict[str, Any]) -> dict[str, Any]:
        _tenant(tenant)
        if _role(actor) != "author":
            raise PermissionError
        if (
            body.keys() != {"threadId", "revision", "archived"}
            or type(body["revision"]) is not int
            or type(body["archived"]) is not bool
        ):
            raise ValueError
        thread = _identifier(body["threadId"])
        with self.store._db._transaction() as cur:
            ws, traces = _load(cur, tenant, lock=True)
            row = ws._items.get(thread)
            if (
                not row
                or row["status"] != "completed"
                or row["revision"] != body["revision"]
            ):
                raise Conflict
            state = _snapshot(cur, tenant, actor, ws, traces)
            current = next(i for i in state["items"] if i["threadId"] == thread)
            if current["archived"] != body["archived"]:
                cur.execute(
                    """INSERT INTO maple_workspace_v1.archives
                    (tenant,trace,actor,archived) VALUES (%s,%s,%s,%s)""",
                    (tenant, traces[thread], actor, body["archived"]),
                )
        return self.read(tenant, actor)

    def work(
        self,
        tenant: str,
        actor: str,
        body: dict[str, Any],
        authorize: Callable[[], str] | None = None,
        notify: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        _tenant(tenant)
        if _role(actor) != "author":
            raise PermissionError
        if body.keys() - {"parentRunId"} != {
            "threadId",
            "runId",
            "question",
            "document",
        }:
            raise ValueError
        thread, run = _identifier(body["threadId"]), _identifier(body["runId"])
        question = _question(body["question"])
        parent = _identifier(body["parentRunId"]) if "parentRunId" in body else None
        document = body["document"]
        if not isinstance(document, str) or len(document.encode()) > 4096:
            raise ValueError
        if self.runtime:
            if document or question == "/mcp" or question.startswith("/mcp "):
                raise ValueError
            body = dict(body, question=question)
        digest = hashlib.sha256(
            (actor if self.runtime else document).encode()
        ).hexdigest()
        lease = uuid4().hex
        with self.store._db._transaction() as cur:
            ws, _ = _load(cur, tenant, lock=True)
            cur.execute(
                "SELECT digest FROM maple_workspace_v1.runs WHERE tenant=%s AND run=%s",
                (tenant, run),
            )
            prior = cur.fetchone()
            replay = _preflight(ws, thread, run, question, parent)
            if replay:
                if not prior or prior[0] != digest:
                    raise Conflict
            else:
                history = ws._items.get(thread, {}).get("runs", [])
                if _active(cur, tenant):
                    raise Conflict
                policy = _policy(cur, tenant)
                if (
                    max(policy["used"].values()) + _MAX > policy["tokens"]
                    or policy["spentNusd"] + 3 * _MAX * _PRICE > policy["costNusd"]
                ):
                    raise OverflowError
                if self.runtime:
                    payload = runtime_lab.reserve(
                        cur, tenant, actor, body, history, self.model
                    )
                cur.execute(
                    """INSERT INTO maple_workspace_v1.jobs
                    VALUES (%s,%s,%s,%s,'router',
                         clock_timestamp()+'60 seconds'::interval)
                    ON CONFLICT (tenant) DO UPDATE SET lease=excluded.lease,
                    thread=excluded.thread,run=excluded.run,agent=excluded.agent,
                    expires=excluded.expires""",
                    (tenant, lease, thread, run),
                )
        if replay:
            return self.read(tenant, actor)

        def check() -> None:
            if authorize and authorize() != f"{tenant}.{actor}":
                raise PermissionError

        def step(agent: str) -> None:
            check()
            with self.store._db._transaction() as cur:
                cur.execute(
                    """UPDATE maple_workspace_v1.jobs SET agent=%s
                    WHERE tenant=%s AND lease=%s AND expires>clock_timestamp()
                    RETURNING lease""",
                    (agent, tenant, lease),
                )
                if not cur.fetchone():
                    raise Conflict

        started = monotonic()
        try:
            if self.runtime:

                def progress(event: dict[str, Any]) -> None:
                    check()
                    if event["kind"] == "claimed":
                        step(event["stage"])
                    if notify:
                        notify(event)

                check()
                result = runtime_lab.engine.drive(self.store._db, payload, progress)
                draft, source, steps, stats = (
                    result[k] for k in ("draft", "source", "steps", "stats")
                )
            else:
                draft, source, steps = agents.execute(
                    tenant, actor, question, history, document, self.port, step
                )
                stats = dict(
                    promptTokens=None, completionTokens=None, costNusd=None, model=False
                )
            check()
            stats["latencyMs"] = int((monotonic() - started) * 1000)
            with self.store._db._transaction() as cur:
                ws, traces = _load(cur, tenant, lock=True)
                cur.execute(
                    """DELETE FROM maple_workspace_v1.jobs WHERE tenant=%s
                    AND lease=%s AND expires>clock_timestamp() RETURNING lease""",
                    (tenant, lease),
                )
                if not cur.fetchone():
                    raise Conflict
                if self.runtime:
                    cur.execute(
                        "DELETE FROM maple_workspace_v1.pending WHERE tenant=%s",
                        (tenant,),
                    )
                ws.create("author", thread, run, question, draft, source, parent)
                _save(cur, tenant, ws, traces, thread, actor, "turn", stats)
                cur.execute(
                    "INSERT INTO maple_workspace_v1.runs VALUES (%s,%s,%s,%s)",
                    (tenant, run, digest, json.dumps(steps)),
                )
        except Exception:
            with self.store._db._transaction() as cur:
                cur.execute(
                    "DELETE FROM maple_workspace_v1.jobs WHERE tenant=%s AND lease=%s",
                    (tenant, lease),
                )
            raise
        return self.read(tenant, actor)


@dataclass(frozen=True)
class AgentReport(Reader):
    writable: bool = False

    def snapshot(self) -> dict[str, Any]:
        result = super().snapshot()
        with self.store._db._transaction() as cur:
            return dict(
                result, policy=_policy(cur, self.tenant), writable=self.writable
            )

    def budget(self, body: dict[str, Any]) -> dict[str, Any]:
        if not self.writable:
            raise PermissionError
        if (
            body.keys() != {"tokens", "costNusd", "revision"}
            or any(type(x) is not int for x in body.values())
            or not 0 <= body["tokens"] <= 10000000
            or not 0 <= body["costNusd"] <= 3000000000
        ):
            raise ValueError
        with self.store._db._transaction() as cur:
            _load(cur, self.tenant, lock=True)
            if (
                _active(cur, self.tenant)
                or (
                    self.store._db.database == runtime_lab.DATABASE
                    and runtime_lab.pending(cur, self.tenant)
                )
                or _policy(cur, self.tenant)["revision"] != body["revision"]
            ):
                raise Conflict
            cur.execute(
                """INSERT INTO maple_workspace_v1.budgets
                (tenant,revision,tokens,cost) VALUES (%s,%s,%s,%s)""",
                (self.tenant, body["revision"] + 1, body["tokens"], body["costNusd"]),
            )
        return self.snapshot()
