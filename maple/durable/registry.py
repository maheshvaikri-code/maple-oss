# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Workspace-scoped worker discovery with server-issued incarnations.

With a worker grant for echo@1 and a configured database::

    registry = Registry(db, "lab")
    incarnation = registry.register("node-1", ["echo@1"])
    registry.renew("node-1", incarnation)
    agents = registry.discover("echo@1")
    registry.withdraw("node-1", incarnation)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Sequence, cast

from .db import Database, DurableError

__all__ = ["Registry"]

REGISTRY_SQL = r"""
CREATE TABLE IF NOT EXISTS maple_v1.agents (
    workspace text NOT NULL CHECK (workspace ~ '^[A-Za-z0-9_-]{1,100}$'),
    agent_id text NOT NULL CHECK (agent_id ~ '^[A-Za-z0-9_.:-]{1,128}$'),
    incarnation text NOT NULL,
    principal text NOT NULL,
    capabilities text[] NOT NULL CHECK (cardinality(capabilities) BETWEEN 1 AND 64),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (workspace, agent_id)
);
CREATE INDEX IF NOT EXISTS agents_capabilities
    ON maple_v1.agents USING gin(capabilities);

CREATE OR REPLACE FUNCTION maple_v1.register_agent(
    ws text, agent text, capabilities_json text, ttl text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE
    parsed jsonb;
    caps text[];
    token text := gen_random_uuid()::text;
BEGIN
    IF coalesce(ws, '') !~ '^[A-Za-z0-9_-]{1,100}$'
       OR coalesce(agent, '') !~ '^[A-Za-z0-9_.:-]{1,128}$'
       OR coalesce(ttl, '') !~ '^[1-9][0-9]{0,3}$'
       OR octet_length(capabilities_json) > 20000 THEN
        RAISE EXCEPTION 'INVALID_REGISTRATION';
    END IF;
    BEGIN
        parsed := capabilities_json::jsonb;
    EXCEPTION WHEN data_exception THEN
        RAISE EXCEPTION 'INVALID_CAPABILITIES';
    END;
    IF ttl::integer > 3600 OR jsonb_typeof(parsed) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'INVALID_REGISTRATION';
    END IF;
    IF jsonb_array_length(parsed) NOT BETWEEN 1 AND 64
       OR EXISTS (SELECT FROM jsonb_array_elements(parsed) AS item
                  WHERE jsonb_typeof(item) <> 'string') THEN
        RAISE EXCEPTION 'INVALID_CAPABILITIES';
    END IF;
    caps := ARRAY(SELECT DISTINCT jsonb_array_elements_text(parsed) ORDER BY 1);
    IF cardinality(caps) <> jsonb_array_length(parsed)
       OR EXISTS (SELECT FROM unnest(caps) cap
                  WHERE cap !~ '^[A-Za-z0-9_.@-]{1,160}$') THEN
        RAISE EXCEPTION 'INVALID_CAPABILITIES';
    END IF;
    IF EXISTS (SELECT FROM unnest(caps) cap
               WHERE maple_v1.allowed(ws, 'worker', cap) IS NOT TRUE) THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    -- Conflict evaluation locks the current owner before checking expiry.
    INSERT INTO maple_v1.agents AS a
        (workspace, agent_id, incarnation, principal, capabilities, expires_at)
    VALUES (ws, agent, token, session_user, caps,
            clock_timestamp() + make_interval(secs => ttl::integer))
    ON CONFLICT (workspace, agent_id) DO UPDATE SET
        incarnation = token, principal = session_user, capabilities = caps,
        expires_at = clock_timestamp() + make_interval(secs => ttl::integer)
    WHERE a.expires_at <= clock_timestamp();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'AGENT_BUSY';
    END IF;
    RETURN to_jsonb(token);
END $$;

CREATE OR REPLACE FUNCTION maple_v1.renew_agent(
    ws text, agent text, token text, ttl text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
BEGIN
    IF coalesce(ttl, '') !~ '^[1-9][0-9]{0,3}$' THEN
        RAISE EXCEPTION 'INVALID_TTL';
    END IF;
    IF ttl::integer > 3600 THEN
        RAISE EXCEPTION 'INVALID_TTL';
    END IF;
    -- A lock wait must not resurrect an incarnation that expired during the wait.
    PERFORM 1 FROM maple_v1.agents
    WHERE workspace = ws AND agent_id = agent AND principal = session_user
          AND incarnation = token FOR UPDATE;
    UPDATE maple_v1.agents
    SET expires_at = clock_timestamp() + make_interval(secs => ttl::integer)
    WHERE workspace = ws AND agent_id = agent AND principal = session_user
          AND incarnation = token AND expires_at > clock_timestamp()
          AND NOT EXISTS (SELECT FROM unnest(capabilities) cap
                          WHERE maple_v1.allowed(ws, 'worker', cap) IS NOT TRUE);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'STALE_AGENT';
    END IF;
    RETURN 'true'::jsonb;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.withdraw_agent(
    ws text, agent text, token text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
BEGIN
    UPDATE maple_v1.agents
    SET expires_at = clock_timestamp()
    WHERE workspace = ws AND agent_id = agent AND principal = session_user
          AND incarnation = token AND expires_at > clock_timestamp()
          AND NOT EXISTS (SELECT FROM unnest(capabilities) cap
                          WHERE maple_v1.allowed(ws, 'worker', cap) IS NOT TRUE);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'STALE_AGENT';
    END IF;
    RETURN 'true'::jsonb;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.discover_agents(
    ws text, requested text, max_results text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE
    can_list_all boolean := maple_v1.allowed(ws, 'submitter')
                            OR maple_v1.allowed(ws, 'operator');
BEGIN
    IF coalesce(requested, '') !~ '^[A-Za-z0-9_.@-]{1,160}$'
       OR coalesce(max_results, '') !~ '^[1-9][0-9]{0,3}$' THEN
        RAISE EXCEPTION 'INVALID_DISCOVERY';
    END IF;
    IF max_results::integer > 1000 THEN
        RAISE EXCEPTION 'INVALID_DISCOVERY';
    END IF;
    IF (can_list_all OR maple_v1.allowed(ws, 'worker', requested)) IS NOT TRUE THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    RETURN (
        SELECT coalesce(jsonb_agg(live ORDER BY agent_id), '[]'::jsonb) FROM (
            SELECT a.agent_id, ARRAY(
                SELECT c FROM unnest(a.capabilities) c
                JOIN maple_v1.grants own ON own.workspace = a.workspace
                    AND own.principal = a.principal AND own.role_name = 'worker'
                    AND own.capability = c
                WHERE can_list_all OR maple_v1.allowed(ws, 'worker', c)
                ORDER BY c
            ) AS capabilities
            FROM maple_v1.agents a
            JOIN maple_v1.grants g ON g.workspace = a.workspace
                AND g.principal = a.principal
                AND g.role_name = 'worker' AND g.capability = requested
            WHERE a.workspace = ws AND a.capabilities @> ARRAY[requested]
                  AND a.expires_at > clock_timestamp()
            ORDER BY a.agent_id LIMIT max_results::integer
        ) live
    );
END $$;

CREATE OR REPLACE FUNCTION maple_v1.route_live(
    ws text, agent text, token text, peer text, requested text
) RETURNS boolean LANGUAGE sql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
    SELECT EXISTS (
        SELECT FROM maple_v1.agents a
        JOIN maple_v1.agents p ON p.workspace = a.workspace
            AND p.agent_id = peer
        JOIN maple_v1.grants g ON g.workspace = p.workspace
            AND g.principal = p.principal
            AND g.role_name = 'worker' AND g.capability = requested
        WHERE a.workspace = ws AND a.agent_id = agent AND a.incarnation = token
            AND a.principal = session_user::text AND a.principal = a.agent_id
            AND p.principal = p.agent_id
            AND maple_v1.allowed(ws, 'worker', requested)
            AND requested = ANY(a.capabilities)
            AND requested = ANY(p.capabilities)
            AND least(a.expires_at, p.expires_at) > clock_timestamp()
    )
$$;
"""


@dataclass(frozen=True)
class Registry:
    """Shareable registry handle. PostgreSQL serializes ownership changes.

    IDs permit ASCII letters, digits and _.:- (1–128 characters). Workspaces
    permit letters, digits and _- (1–100 characters). Capabilities permit
    letters, digits and _.@- (1–160 characters). Invalid inputs
    raise DurableError. Out-of-scope registration or discovery raises FORBIDDEN.
    """

    db: Database
    workspace: str

    def register(
        self, agent_id: str, capabilities: Sequence[str], ttl: int = 30
    ) -> str:
        """Claim 1–64 distinct grants for 1–3600 seconds. Live IDs raise AGENT_BUSY."""
        if (
            isinstance(capabilities, str)
            or not 1 <= len(capabilities) <= 64
            or any(not isinstance(c, str) or len(c) > 160 for c in capabilities)
        ):
            raise DurableError("INVALID_CAPABILITIES")
        return cast(
            str,
            self.db.call(
                "register_agent",
                self.workspace,
                agent_id,
                json.dumps(list(capabilities)),
                ttl,
            ),
        )

    def renew(self, agent_id: str, incarnation: str, ttl: int = 30) -> None:
        """Reset expiry to 1–3600 seconds. Lost ownership raises STALE_AGENT."""
        self.db.call("renew_agent", self.workspace, agent_id, incarnation, ttl)

    def withdraw(self, agent_id: str, incarnation: str) -> None:
        """Expire a live registration. Lost ownership raises STALE_AGENT."""
        self.db.call("withdraw_agent", self.workspace, agent_id, incarnation)

    def discover(self, capability: str, limit: int = 100) -> list[dict[str, object]]:
        """List 1–1000 live IDs with visible capabilities, ordered by agent ID."""
        return cast(
            list[dict[str, object]],
            self.db.call("discover_agents", self.workspace, capability, limit),
        )


def _route_live(
    registry: Registry, agent_id: str, incarnation: str, peer: str, capability: str
) -> bool:
    """Check both named registrations in one snapshot without returning tokens."""
    return (
        registry.db.call(
            "route_live", registry.workspace, agent_id, incarnation, peer, capability
        )
        is True
    )


def _retire_route(db: Database, workspace: str, agent_id: str, capability: str) -> None:
    """Revoke a worker grant and expire its entire registration atomically.

    Only the authority owner has table access. Drain the retiring login's
    sessions first so an in-flight registration cannot race the rotation.
    A missing grant or mismatched registration raises STALE_AGENT and rolls
    back both changes. Regranting requires a fresh registration.
    """
    with db._transaction() as cur:
        cur.execute(
            "DELETE FROM maple_v1.grants WHERE workspace=%s AND principal=%s "
            "AND role_name='worker' AND capability=%s RETURNING 1",
            (workspace, agent_id, capability),
        )
        if cur.fetchone() is None:
            raise DurableError("STALE_AGENT")
        cur.execute(
            "UPDATE maple_v1.agents "
            "SET expires_at=least(expires_at, clock_timestamp()) "
            "WHERE workspace=%s AND agent_id=%s AND principal=agent_id "
            "AND %s=ANY(capabilities) RETURNING 1",
            (workspace, agent_id, capability),
        )
        if cur.fetchone() is None:
            raise DurableError("STALE_AGENT")
