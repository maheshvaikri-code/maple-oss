# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""One dedicated PostgreSQL policy database per tenant (ADR 228)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict

from maple.durable.db import Database, DurableError

from ._managed_policy import Grant, Rule, _validate
from .access_token import is_identifier

_SCHEMA = """
CREATE SCHEMA maple_policy;
REVOKE ALL ON SCHEMA maple_policy FROM PUBLIC;
CREATE TABLE maple_policy.state (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    tenant text COLLATE "C" NOT NULL,
    retention integer NOT NULL CHECK (retention > 0),
    capacity integer NOT NULL CHECK (capacity > 0),
    version bigint NOT NULL DEFAULT 0 CHECK (version >= 0),
    grants jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(grants)='array'),
    rules jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(rules)='array')
);
CREATE TABLE maple_policy.decisions (
    version bigint NOT NULL CHECK (version > 0),
    node text COLLATE "C" NOT NULL CHECK (node ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$'),
    allowed boolean NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX expiry ON maple_policy.decisions(recorded);
REVOKE ALL ON ALL TABLES IN SCHEMA maple_policy FROM PUBLIC;

CREATE FUNCTION maple_policy.acknowledge(text,bigint,text,boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER STRICT SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    seconds integer;
    maximum integer;
BEGIN
    -- Lock against publication. Each subsequent statement must see decisions
    -- committed by earlier lock holders, even if this call waited for them.
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RETURN false;
    END IF;
    SELECT retention, capacity INTO seconds, maximum FROM maple_policy.state
        WHERE tenant=$1 AND version=$2 AND version>0 FOR UPDATE;
    IF NOT FOUND THEN
        RETURN false;
    END IF;
    DELETE FROM maple_policy.decisions
        WHERE recorded <= statement_timestamp() - make_interval(secs => seconds);
    IF (SELECT count(*) FROM maple_policy.decisions) >= maximum THEN
        RETURN false;
    END IF;
    INSERT INTO maple_policy.decisions(version,node,allowed) VALUES ($2,$3,$4);
    RETURN true;
END
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA maple_policy FROM PUBLIC;
"""


class PolicyAuthority:
    """Thread-safe client. Use a separate restricted login for listeners."""

    def __init__(self, db: Database, *, tenant: str) -> None:
        if not isinstance(db, Database) or not is_identifier(tenant):
            raise ValueError("Expected a Database and tenant identifier")
        self._db = db
        self._tenant = tenant

    @property
    def tenant(self) -> str:
        """The tenant expected on every operation."""
        return self._tenant

    def install(self, *, retention_seconds: int, capacity: int = 10000) -> None:
        """Provision once as owner. Both limits must fit positive int32."""
        if not all(
            type(n) is int and 0 < n < 2**31 for n in (retention_seconds, capacity)
        ):
            raise ValueError("Expected positive 32-bit retention and capacity")
        with self._db._transaction() as cur:
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute(_SCHEMA)
            cur.execute(
                "INSERT INTO maple_policy.state(tenant,retention,capacity) "
                "VALUES (%s,%s,%s)",
                (self.tenant, retention_seconds, capacity),
            )

    def grant_runtime(self, user: str) -> None:
        """Grant an existing restricted login only policy read and acknowledgement."""
        if type(user) is not str or not re.fullmatch("[a-z_][a-z0-9_]{0,62}", user):
            raise ValueError("Expected a lowercase PostgreSQL login")
        with self._db._transaction() as cur:
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute(
                """
                SELECT 1 FROM pg_roles r, pg_namespace n, maple_policy.state s
                WHERE n.nspname='maple_policy' AND n.nspowner=current_user::regrole
                  AND s.tenant=%s AND r.rolname=%s AND r.rolcanlogin
                  AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
                           OR r.rolreplication OR r.rolbypassrls)
                  AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
                  AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
                  AND NOT has_schema_privilege(r.oid,n.oid,'CREATE')
                  AND NOT has_table_privilege(r.oid,'maple_policy.state',
                      'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
                  AND NOT has_any_column_privilege(r.oid,'maple_policy.state',
                      'INSERT,UPDATE')
                  AND NOT has_table_privilege(r.oid,'maple_policy.decisions',
                      'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
                  AND NOT has_any_column_privilege(r.oid,'maple_policy.decisions',
                      'SELECT,INSERT,UPDATE')
                """,
                (self.tenant, user),
            )
            if not cur.fetchone():
                raise DurableError("INVALID_GRANT")
            # GRANT requires identifiers. Only quoted, validated names enter DDL.
            cur.execute(f'GRANT USAGE ON SCHEMA maple_policy TO "{user}"')
            cur.execute(f'GRANT SELECT ON maple_policy.state TO "{user}"')
            cur.execute(
                "GRANT EXECUTE ON FUNCTION maple_policy.acknowledge"
                f'(text,bigint,text,boolean) TO "{user}"'
            )

    def publish(
        self,
        *,
        expected_version: int,
        grants: tuple[Grant, ...],
        rules: tuple[Rule, ...],
    ) -> int:
        """Replace the complete policy if the version matches. Start at zero."""
        if type(expected_version) is not int:
            raise ValueError("Expected an integer version")
        version = expected_version + 1
        _validate(version, grants, rules)
        with self._db._transaction() as cur:
            cur.execute(
                "UPDATE maple_policy.state "
                "SET version=%s, grants=%s::jsonb, rules=%s::jsonb "
                "WHERE tenant=%s AND version=%s",
                (
                    version,
                    json.dumps(grants, default=asdict),
                    json.dumps(rules, default=asdict),
                    self.tenant,
                    expected_version,
                ),
            )
            if cur.rowcount != 1:
                raise DurableError("POLICY_CONFLICT")
        return version

    def current(self) -> tuple[int, tuple[Grant, ...], tuple[Rule, ...]]:
        """Fetch and validate the current publication without caching."""
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT version, grants, rules FROM maple_policy.state "
                "WHERE tenant=%s AND version>0",
                (self.tenant,),
            )
            row = cur.fetchone()
        if not row:
            raise DurableError("POLICY_UNAVAILABLE")
        version, assignments, routes = row
        try:
            grants = tuple(Grant(**entry) for entry in assignments)
            for route in routes:
                if type(route["path"]) is not list:
                    raise ValueError
                route["path"] = tuple(route["path"])
            rules = tuple(Rule(**entry) for entry in routes)
            _validate(version, grants, rules)
        except (KeyError, TypeError, ValueError):
            raise DurableError("INVALID_POLICY") from None
        return version, grants, rules

    def acknowledge(self, *, version: int, node: str, allowed: bool) -> bool:
        """Commit one current decision, rejecting stale or full admissions."""
        if (
            type(version) is not int
            or not 0 < version < 2**63
            or not is_identifier(node)
            or type(allowed) is not bool
        ):
            return False
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT maple_policy.acknowledge(%s,%s,%s,%s)",
                (self.tenant, version, node, allowed),
            )
            return cur.fetchone()[0] is True

    def report(self) -> dict[str, dict[str, int]]:
        """Return retained decision counts by node as owner."""
        with self._db._transaction() as cur:
            cur.execute(
                """
                SELECT node, count(*) FILTER (WHERE allowed),
                       count(*) FILTER (WHERE NOT allowed)
                  FROM maple_policy.decisions, maple_policy.state
                 WHERE tenant=%s AND recorded >
                       statement_timestamp() - make_interval(secs => retention)
                 GROUP BY node
                """,
                (self.tenant,),
            )
            return {
                node: {"allowed": yes, "denied": no} for node, yes, no in cur.fetchall()
            }

    def maintain(self) -> int:
        """Purge expired evidence as owner. Schedule even during idle periods."""
        with self._db._transaction() as cur:
            cur.execute(
                """
                DELETE FROM maple_policy.decisions USING maple_policy.state
                 WHERE tenant=%s AND recorded <=
                       statement_timestamp() - make_interval(secs => retention)
                """,
                (self.tenant,),
            )
            return int(cur.rowcount)
