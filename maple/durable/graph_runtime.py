# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Host-pinned Studio graph execution. Only PostgreSQL authorizes transitions."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from time import monotonic
from typing import Any, Mapping, Protocol

from ..autonomy.guardrails import StagePolicy
from ..autonomy.workflow import NodeHandler
from ..designer.studio import _encode, _validate
from ._guarded import GuardedPlan
from .db import Database, DurableError
from .registry import Registry

__all__ = ["Deployment", "grant_observer", "install_dispatch", "serve"]


@dataclass(frozen=True, init=False, repr=False)
class Deployment:
    """Shareable immutable deployment of a <=512 KiB Studio document.

    Workspace starts with an ASCII alphanumeric and permits _- (100 chars).
    Version permits ASCII alphanumerics and _.- (1–79 chars). Implementation
    starts with an ASCII alphanumeric and permits _.:- (128 chars total).
    The operator verifies this revision against the installed handlers.
    Invalid documents or identifiers raise DurableError before database I/O.
    """

    plan: GuardedPlan
    implementation: str
    _snapshot: str

    def __init__(
        self,
        document: dict[str, Any],
        workspace: str,
        version: str,
        implementation: str,
    ) -> None:
        if (
            type(workspace) is not str
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", workspace)
            or type(implementation) is not str
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", implementation)
        ):
            raise DurableError("INVALID_PLAN")
        try:
            encoded = _encode(document)
            if len(encoded.encode()) > 512 * 1024:
                raise ValueError
            bound = json.loads(encoded)
            if bound != document:
                raise ValueError
            preview = _validate(bound)
            bound["policy"]["tenant"] = workspace
            policy = StagePolicy(_encode(bound["policy"]))
            plan = GuardedPlan(preview.graph, policy, version, effects=preview.effects)
        except (TypeError, ValueError, RecursionError, OverflowError, KeyError):
            raise DurableError("INVALID_PLAN") from None
        # Finish construction before sharing. Every GuardedPlan action, including
        # approval binding, uses this same pin. Canvas positions are cosmetic.
        pin = hashlib.sha256(
            _encode(["graph-runtime-v1", plan.fingerprint, implementation]).encode()
        ).hexdigest()
        object.__setattr__(plan, "fingerprint", pin)
        object.__setattr__(self, "plan", plan)
        object.__setattr__(self, "implementation", implementation)
        object.__setattr__(self, "_snapshot", _encode(bound))

    @property
    def document(self) -> dict[str, Any]:
        """Detached graph and workspace-bound policy. Contains private rules."""
        return dict(json.loads(self._snapshot))

    @property
    def workspace(self) -> str:
        return self.plan.workspace

    @property
    def capability(self) -> str:
        return self.plan.cap

    def define(self, owner: Database) -> None:
        """Idempotently install the active pin or raise VERSION_CONFLICT."""
        self.plan.define(owner)


_SQL = """
CREATE INDEX IF NOT EXISTS guard_dispatch_candidates
    ON maple_v1.guard_runs(workspace,cap,rid)
    WHERE state IN ('ready','leased');

CREATE OR REPLACE FUNCTION maple_v1.guard_poll(
    ws text, capability text, pin text, aid text, token text
) RETURNS text LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE enabled boolean; candidate text;
BEGIN
    PERFORM require_worker(ws,aid,token,capability);
    SELECT active INTO enabled FROM guard_plans
      WHERE workspace=ws AND cap=capability AND fingerprint=pin FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'PLAN_MISMATCH'; END IF;
    IF NOT enabled THEN RAISE EXCEPTION 'POLICY_REVOKED'; END IF;

    -- Oldest last transition first. A cyclic graph returns to the tail.
    -- Discovery is advisory. Only guard_action('claim') can transfer a lease.
    SELECT r.rid INTO candidate FROM guard_runs r
      WHERE r.workspace=ws AND r.cap=capability
        AND (r.state='ready' OR (r.state='leased' AND r.expires<=statement_timestamp()))
      ORDER BY (SELECT e.seq FROM guard_events e
                WHERE e.workspace=ws AND e.rid=r.rid ORDER BY e.seq DESC LIMIT 1)
      LIMIT 1 FOR UPDATE OF r SKIP LOCKED;
    PERFORM require_worker(ws,aid,token,capability);
    RETURN candidate;
END $$;
REVOKE ALL ON FUNCTION maple_v1.guard_poll(text,text,text,text,text) FROM PUBLIC;

CREATE OR REPLACE FUNCTION maple_v1.graph_progress(
    ws text, capability text, pin text, id text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE enabled boolean; progress jsonb;
BEGIN
    IF NOT allowed(ws,'graph_observer',capability) THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    SELECT active INTO enabled FROM guard_plans
      WHERE workspace=ws AND cap=capability AND fingerprint=pin FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'PLAN_MISMATCH'; END IF;
    SELECT jsonb_build_object(
        'state',r.state,'generation',r.generation,'active',enabled,
        'checkpoint',CASE WHEN r.checkpoint IS NULL THEN '{}'::jsonb
            ELSE jsonb_build_object('next_node',r.checkpoint->'next_node',
                                    'completed_nodes',r.checkpoint->'completed_nodes')
            END,
        'events',coalesce((SELECT jsonb_agg(to_jsonb(e) ORDER BY seq)
            FROM (SELECT seq,event,generation,recorded FROM guard_events
                  WHERE workspace=ws AND rid=id ORDER BY seq DESC LIMIT 256) e),
            '[]'::jsonb))
      INTO progress FROM guard_runs r
      WHERE r.workspace=ws AND r.cap=capability AND r.rid=id;
    IF NOT FOUND THEN RAISE EXCEPTION 'RUN_NOT_FOUND'; END IF;
    RETURN progress;
END $$;
REVOKE ALL ON FUNCTION maple_v1.graph_progress(text,text,text,text) FROM PUBLIC;
"""


def install_dispatch(owner: Database) -> None:
    """Install once after Database.install and before Database.grant. Safe to repeat."""
    with owner._transaction() as cur:
        cur.execute("SELECT pg_catalog.pg_advisory_xact_lock(182731109)")
        cur.execute(
            "SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='maple_v1' "
            "AND nspowner=current_user::pg_catalog.regrole"
        )
        if not cur.fetchone():
            raise DurableError("UNTRUSTED_SCHEMA")
        cur.execute("SET LOCAL search_path=pg_catalog,maple_v1,pg_temp")
        cur.execute(_SQL)


def grant_observer(owner: Database, principal: str, deployment: Deployment) -> None:
    """Allow a dedicated login to read one deployment's redacted run progress.

    Call after define. Repeating the same grant has no effect. This does not
    remove other permissions, so never reuse a privileged login.
    """
    if (
        type(principal) is not str
        or not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", principal)
        or type(deployment) is not Deployment
    ):
        raise DurableError("INVALID_GRANT")
    plan = deployment.plan
    with owner._transaction() as cur:
        cur.execute(
            "SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=%s AND rolcanlogin",
            (principal,),
        )
        if not cur.fetchone():
            raise DurableError("INVALID_GRANT")
        cur.execute(
            "SELECT 1 FROM maple_v1.guard_plans WHERE workspace=%s "
            "AND cap=%s AND fingerprint=%s FOR SHARE",
            (plan.workspace, plan.cap, plan.fingerprint),
        )
        if not cur.fetchone():
            raise DurableError("PLAN_MISMATCH")
        cur.execute(
            "INSERT INTO maple_v1.grants(principal,workspace,role_name,capability) "
            "VALUES(%s,%s,'graph_observer',%s) ON CONFLICT DO NOTHING",
            (principal, plan.workspace, plan.cap),
        )
        cur.execute(f'GRANT USAGE ON SCHEMA maple_v1 TO "{principal}"')
        cur.execute(
            "GRANT EXECUTE ON FUNCTION maple_v1.allowed(text,text,text), "
            f'maple_v1.graph_progress(text,text,text,text) TO "{principal}"'
        )


class _Stop(Protocol):
    def is_set(self) -> bool: ...
    def wait(self, timeout: float) -> object: ...


def serve(
    db: Database,
    deployment: Deployment,
    agent: str,
    handlers: Mapping[str, NodeHandler],
    stop: _Stop,
    *,
    lease: int = 30,
    interval: float = 0.5,
    max_steps: int | None = None,
) -> int:
    """Run until stopped between transitions or max_steps transitions commit.

    Use a unique registry agent ID (1–128 ASCII alphanumerics or _.:-).
    Supply every node's trusted handler, including concurrent fork branches.
    Handlers must finish inside the 1–300 second lease. Idle polling waits
    (0,60] seconds and does not count toward the optional positive step limit.
    Returns committed transition count, including pauses and reconciliation.
    Authority failures propagate as DurableError. A crashed worker expires.
    """
    if (
        type(deployment) is not Deployment
        or type(agent) is not str
        or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", agent)
        or type(lease) is not int
        or not 1 <= lease <= 300
        or type(interval) not in (int, float)
        or not 0 < interval <= 60
        or (max_steps is not None and (type(max_steps) is not int or max_steps < 1))
        or not callable(getattr(stop, "is_set", None))
        or not callable(getattr(stop, "wait", None))
    ):
        raise DurableError("INVALID_WORKER")
    if not isinstance(handlers, Mapping):
        raise DurableError("INVALID_HANDLERS")
    local = dict(handlers)
    if local.keys() != deployment.document["graph"]["nodes"].keys() or not all(
        callable(fn) for fn in local.values()
    ):
        raise DurableError("INVALID_HANDLERS")
    if stop.is_set():
        return 0
    plan = deployment.plan
    registry = Registry(db, plan.workspace)
    ttl = max(30, 3 * lease, int(3 * interval))
    renew_at = monotonic() + ttl / 3
    token = registry.register(agent, [plan.cap], ttl)
    steps = 0
    # On authority loss propagate the original error and let the bounded
    # registration expire. A failed withdrawal could mask that error.
    while (max_steps is None or steps < max_steps) and not stop.is_set():
        if monotonic() >= renew_at:
            renew_at = monotonic() + ttl / 3
            registry.renew(agent, token, ttl)
        run = db.call(
            "guard_poll", plan.workspace, plan.cap, plan.fingerprint, agent, token
        )
        if stop.is_set():
            break
        if run is None:
            stop.wait(interval)
            continue
        try:
            plan.step(db, run, agent, token, local, ttl=lease)
        except DurableError as exc:
            if exc.code != "NOT_READY":
                raise
            # Another process won the claim between discovery and step.
            continue
        steps += 1
    registry.withdraw(agent, token)
    return steps
