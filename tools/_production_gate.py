# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in PostgreSQL admission for registered graph deployments (ADR 287)."""

from __future__ import annotations

import re
from typing import Any

from maple.durable.db import Database, DurableError
from maple.durable.graph_runtime import Deployment
from maple.durable.graph_runtime import grant_observer as _grant_progress

_SQL = """
CREATE TABLE IF NOT EXISTS maple_v1.production_workspaces (
    workspace text PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS maple_v1.production_releases (
    workspace text REFERENCES maple_v1.production_workspaces,
    graph text, revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
    live text, live_pin text, candidate text, candidate_pin text, proposer text,
    PRIMARY KEY (workspace,graph),
    CHECK ((live IS NULL) = (live_pin IS NULL)),
    CHECK ((candidate IS NULL) = (candidate_pin IS NULL)),
    CHECK ((candidate IS NULL) = (proposer IS NULL))
);
CREATE TABLE IF NOT EXISTS maple_v1.production_history (
    workspace text, graph text, revision bigint,
    capability text NOT NULL, fingerprint text NOT NULL,
    action text NOT NULL CHECK (action IN ('propose','approve','reject','pause')),
    actor text NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (workspace,graph,revision),
    FOREIGN KEY (workspace,graph) REFERENCES maple_v1.production_releases
);
CREATE INDEX IF NOT EXISTS production_recent
    ON maple_v1.production_history(workspace,capability,fingerprint,revision DESC);
CREATE INDEX IF NOT EXISTS production_by_cap
    ON maple_v1.guard_runs(workspace,cap);

CREATE OR REPLACE FUNCTION maple_v1.production_login(ws text, expected text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
    SELECT count(*)=1 AND count(*) FILTER (
        WHERE workspace=ws AND capability='' AND role_name=expected
          AND expected IN ('operator','approver'))=1
      FROM grants WHERE principal=session_user
$$;

-- guard_action locks the plan first. Hold the shared release lock through commit.
-- AFTER INSERT allows an identical retry to recover its prior receipt after pause.
CREATE OR REPLACE FUNCTION maple_v1.production_admit()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
BEGIN
    IF TG_RELID <> 'maple_v1.guard_runs'::regclass OR TG_OP <> 'INSERT'
       OR TG_WHEN <> 'AFTER' OR TG_LEVEL <> 'ROW' THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    IF EXISTS (SELECT FROM production_workspaces WHERE workspace=NEW.workspace) THEN
        PERFORM FROM production_releases r JOIN guard_plans p
          ON p.workspace=r.workspace AND p.cap=r.live AND p.fingerprint=r.live_pin
          WHERE r.workspace=NEW.workspace AND r.graph=split_part(NEW.cap,'@',1)
            AND r.live=NEW.cap AND p.active FOR SHARE OF r,p;
        IF NOT FOUND THEN RAISE EXCEPTION 'RELEASE_INACTIVE'; END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER production_admit AFTER INSERT ON maple_v1.guard_runs
    FOR EACH ROW EXECUTE FUNCTION maple_v1.production_admit();

CREATE OR REPLACE FUNCTION maple_v1.production_summary(ws text, target text, pin text)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE r production_releases; n bigint; enabled boolean;
BEGIN
    IF NOT (allowed(ws,'operator') OR allowed(ws,'approver') OR allowed(ws,'submitter')
        OR allowed(ws,'worker',target) OR allowed(ws,'graph_observer',target)) THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    SELECT active INTO enabled FROM guard_plans
      WHERE workspace=ws AND cap=target AND fingerprint=pin FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'PLAN_MISMATCH'; END IF;
    IF NOT enabled THEN RAISE EXCEPTION 'POLICY_REVOKED'; END IF;
    IF NOT EXISTS (SELECT FROM production_workspaces WHERE workspace=ws) THEN
        RAISE EXCEPTION 'NOT_ENROLLED';
    END IF;
    SELECT * INTO r FROM production_releases
      WHERE workspace=ws AND graph=split_part(target,'@',1) FOR SHARE;
    SELECT count(*) INTO n FROM agents a JOIN grants g
      ON g.workspace=a.workspace AND g.principal=a.principal
      WHERE a.workspace=ws AND target=ANY(a.capabilities)
        AND g.role_name='worker' AND g.capability=target
        AND a.expires_at>clock_timestamp();
    RETURN jsonb_build_object('capability',target,'fingerprint',pin,
      'revision',coalesce(r.revision,0),'workers',n,'ready',n>0,
      'active',coalesce(r.live=target AND r.live_pin=pin,false),
      'pending',coalesce(r.candidate=target AND r.candidate_pin=pin,false),
      'recent',(SELECT coalesce(jsonb_agg(h ORDER BY revision DESC),'[]'::jsonb)
        FROM (SELECT action,recorded AS at,revision FROM production_history
          WHERE workspace=ws AND capability=target AND fingerprint=pin
          ORDER BY revision DESC LIMIT 20) h));
END $$;

CREATE OR REPLACE FUNCTION maple_v1.production_status(ws text, target text, pin text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE summary jsonb; observed timestamptz;
BEGIN
    summary := production_summary(ws,target,pin);
    -- Ordinary submissions and worker startup need only the enrollment check.
    IF NOT (allowed(ws,'operator') OR allowed(ws,'approver')
            OR allowed(ws,'graph_observer',target)) THEN
        RETURN summary;
    END IF;
    observed := clock_timestamp();
    RETURN summary || jsonb_build_object('health', (
        SELECT jsonb_build_object(
          'queued',count(*) FILTER (WHERE state='ready'),
          'running',count(*) FILTER (WHERE state='leased' AND expires>observed),
          'expired',count(*) FILTER (WHERE state='leased' AND expires<=observed),
          'waiting',count(*) FILTER (WHERE state='awaiting_approval'),
          'failed',count(*) FILTER (WHERE state='failed'),
          'completed',count(*) FILTER (WHERE state='completed'),
          'uncertain',count(*) FILTER (WHERE state='needs_reconciliation'),
          'oldest_seconds',greatest(0,floor(extract(epoch FROM observed -
              min((SELECT e.recorded FROM guard_events e
                     WHERE e.workspace=ws AND e.rid=g.rid
                     ORDER BY e.seq DESC LIMIT 1)) FILTER (WHERE state='ready')
          )))::bigint)
        FROM guard_runs g WHERE g.workspace=ws AND g.cap=target
    ));
END $$;

CREATE OR REPLACE FUNCTION maple_v1.production_control(
    ws text, target text, pin text, op text, expected text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE r production_releases; enabled boolean;
    name_key text := split_part(target,'@',1);
BEGIN
    IF op IS NULL OR op NOT IN ('propose','approve','reject','pause') THEN
        RAISE EXCEPTION 'INVALID_OPERATION';
    END IF;
    PERFORM FROM grants WHERE workspace=ws AND principal=session_user AND capability=''
      AND role_name=CASE WHEN op IN ('propose','pause') THEN 'operator'
                         ELSE 'approver' END
      FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    SELECT active INTO enabled FROM guard_plans
      WHERE workspace=ws AND cap=target AND fingerprint=pin FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'PLAN_MISMATCH'; END IF;
    IF NOT enabled THEN RAISE EXCEPTION 'POLICY_REVOKED'; END IF;
    IF NOT EXISTS (SELECT FROM production_workspaces WHERE workspace=ws) THEN
        RAISE EXCEPTION 'NOT_ENROLLED';
    END IF;
    INSERT INTO production_releases(workspace,graph) VALUES(ws,name_key)
        ON CONFLICT DO NOTHING;
    SELECT * INTO STRICT r FROM production_releases
        WHERE workspace=ws AND graph=name_key FOR UPDATE;
    IF expected IS DISTINCT FROM r.revision::text THEN
        RAISE EXCEPTION 'STALE_REVISION';
    END IF;

    IF op='propose' THEN
        IF r.live=target OR r.candidate=target THEN
            RAISE EXCEPTION 'INVALID_RELEASE';
        END IF;
        r.candidate:=target; r.candidate_pin:=pin; r.proposer:=session_user;
    ELSIF op='pause' THEN
        IF r.live IS DISTINCT FROM target OR r.live_pin IS DISTINCT FROM pin THEN
            RAISE EXCEPTION 'INVALID_RELEASE';
        END IF;
        r.live:=NULL; r.live_pin:=NULL;
    ELSE
        IF r.candidate IS DISTINCT FROM target
           OR r.candidate_pin IS DISTINCT FROM pin THEN
            RAISE EXCEPTION 'INVALID_RELEASE';
        END IF;
        IF r.proposer=session_user THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        IF op='approve' THEN
            PERFORM FROM grants WHERE workspace=ws AND principal=r.proposer
              AND role_name='operator' AND capability='' FOR SHARE;
            IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
            PERFORM FROM agents a JOIN grants g
              ON g.workspace=a.workspace AND g.principal=a.principal
              WHERE a.workspace=ws AND target=ANY(a.capabilities)
                AND g.role_name='worker' AND g.capability=target
                AND a.expires_at>clock_timestamp() LIMIT 1 FOR SHARE OF a,g SKIP LOCKED;
            IF NOT FOUND THEN RAISE EXCEPTION 'NO_LIVE_WORKER'; END IF;
            r.live:=target; r.live_pin:=pin;
        END IF;
        r.candidate:=NULL; r.candidate_pin:=NULL; r.proposer:=NULL;
    END IF;
    UPDATE production_releases SET revision=r.revision+1,
        live=r.live,live_pin=r.live_pin,
        candidate=r.candidate,candidate_pin=r.candidate_pin,proposer=r.proposer
        WHERE workspace=ws AND graph=name_key;
    INSERT INTO production_history(
        workspace,graph,revision,capability,fingerprint,action,actor)
        VALUES(ws,name_key,r.revision+1,target,pin,op,session_user);
    RETURN production_summary(ws,target,pin);
END $$;
REVOKE ALL ON FUNCTION maple_v1.production_admit(),
    maple_v1.production_login(text,text),
    maple_v1.production_summary(text,text,text),
    maple_v1.production_status(text,text,text),
    maple_v1.production_control(text,text,text,text,text) FROM PUBLIC;
"""


def install(owner: Database, workspace: str) -> None:
    """Enroll after core install, before granting workers or admitting traffic."""
    if type(workspace) is not str or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", workspace
    ):
        raise DurableError("INVALID_WORKSPACE")
    with owner._transaction() as cur:
        cur.execute("SELECT pg_catalog.pg_advisory_xact_lock(182731109)")
        cur.execute("SET LOCAL search_path=pg_catalog,maple_v1,pg_temp")
        cur.execute(
            "SELECT 1 FROM pg_namespace WHERE nspname='maple_v1' "
            "AND nspowner=current_user::regrole"
        )
        if not cur.fetchone():
            raise DurableError("UNTRUSTED_SCHEMA")
        cur.execute("LOCK TABLE maple_v1.guard_plans IN EXCLUSIVE MODE")
        cur.execute(_SQL)
        # Invalidate pre-enrollment repeatable-read snapshots. guard_action
        # takes FOR SHARE on the pin before attempting to insert a run.
        cur.execute(
            "WITH added AS (INSERT INTO maple_v1.production_workspaces VALUES(%s) "
            "ON CONFLICT DO NOTHING RETURNING workspace) "
            "UPDATE maple_v1.guard_plans SET active=active "
            "WHERE workspace IN (SELECT workspace FROM added)",
            (workspace,),
        )


def grant_observer(owner: Database, principal: str, deployment: Deployment) -> None:
    """Grant scoped progress and release status to a dedicated observer login."""
    _grant_progress(owner, principal, deployment)
    with owner._transaction() as cur:
        # _grant_progress validates the identifier against a strict ASCII allowlist.
        cur.execute(
            "GRANT EXECUTE ON FUNCTION maple_v1.production_status(text,text,text) "
            f'TO "{principal}"'
        )


def control(
    db: Database,
    deployment: Deployment,
    action: str = "status",
    revision: int | None = None,
    *,
    health: bool = False,
) -> dict[str, Any]:
    """Read release status (optionally with volatile health) or change revision."""
    if type(deployment) is not Deployment or type(action) is not str:
        raise DurableError("INVALID_REQUEST")
    args = (deployment.workspace, deployment.capability, deployment.plan.fingerprint)
    if action == "status" and revision is None:
        status = dict(db.call("production_status", *args))
        if not health:
            status.pop("health", None)
        return status
    if action not in ("propose", "pause", "approve", "reject"):
        raise DurableError("INVALID_OPERATION")
    if type(revision) is not int or not 0 <= revision < 2**63:
        raise DurableError("INVALID_REVISION")
    return dict(db.call("production_control", *args, action, revision))
