# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Independent review of immutable changes to an initialized authority (ADR 229)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict

from maple.durable.db import Database, DurableError

from ._authority import PolicyAuthority
from ._managed_policy import Grant, Rule, _validate

_SCHEMA = """
CREATE TABLE maple_policy.operators (
    principal oid PRIMARY KEY,
    reviewer boolean NOT NULL
);
CREATE TABLE maple_policy.changes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    author name NOT NULL,
    principal oid NOT NULL,
    base bigint NOT NULL CHECK (base > 0 AND base < 9223372036854775807),
    grants jsonb NOT NULL,
    rules jsonb NOT NULL,
    expires timestamptz NOT NULL,
    reviewer name,
    approved boolean,
    CHECK ((reviewer IS NULL) = (approved IS NULL)),
    CHECK (author <> reviewer)
);
CREATE INDEX change_expiry ON maple_policy.changes(expires);
REVOKE ALL ON maple_policy.changes, maple_policy.operators FROM PUBLIC;

-- NULL means neither operator role. A later runtime grant disables both.
CREATE FUNCTION maple_policy.is_reviewer() RETURNS boolean
LANGUAGE sql AS $$
    SELECT reviewer FROM maple_policy.operators
     WHERE principal=session_user::regrole
       AND NOT has_function_privilege(session_user,
            'maple_policy.acknowledge(text,bigint,text,boolean)','EXECUTE')
$$;

-- Mirror _managed_policy._validate at the SQL boundary. Reconstruct each
-- object to require exact keys and JSON string types, including path members.
CREATE FUNCTION maple_policy.identifier(jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE AS $$
    SELECT jsonb_typeof($1)='string' AND
        ($1 #>> '{}') COLLATE "C" ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$'
$$;

CREATE FUNCTION maple_policy.propose(text,bigint,jsonb,jsonb) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER STRICT SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    change_id uuid;
    levels text[] := ARRAY['public','internal','confidential','restricted'];
BEGIN
    IF maple_policy.is_reviewer() IS NOT FALSE THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    IF octet_length($3::text)+octet_length($4::text)>1048576
       OR jsonb_typeof($3)<>'array' OR jsonb_typeof($4)<>'array' THEN
        RAISE EXCEPTION 'INVALID_POLICY';
    END IF;
    IF EXISTS (
        SELECT FROM jsonb_array_elements($3) g WHERE (
            g = jsonb_build_object('subject',g->'subject','client_id',g->'client_id',
                'role',g->'role','purpose',g->'purpose','clearance',g->>'clearance',
                'expires_at',g->'expires_at')
            AND maple_policy.identifier(g->'subject')
            AND maple_policy.identifier(g->'client_id')
            AND maple_policy.identifier(g->'role')
            AND maple_policy.identifier(g->'purpose')
            AND (g->>'clearance') COLLATE "C" = ANY(levels)
            AND jsonb_typeof(g->'expires_at')='number'
            AND (g->>'expires_at') COLLATE "C" ~ '^[1-9][0-9]{0,18}$'
        ) IS NOT TRUE
    ) OR EXISTS (
        SELECT FROM jsonb_array_elements($4) r WHERE (
            r = jsonb_build_object('role',r->'role','purpose',r->'purpose',
                'method',r->>'method','path',r->'path','scope',r->>'scope',
                'classification',r->>'classification')
            AND maple_policy.identifier(r->'role')
            AND maple_policy.identifier(r->'purpose')
            AND (r->>'method') COLLATE "C" IN ('GET','POST')
            AND (r->>'classification') COLLATE "C" = ANY(levels)
            AND (r->>'scope') COLLATE "C" ~
                '^[a-z][a-z0-9_.-]{0,63}:[a-z][a-z0-9_.-]{0,63}$'
            AND jsonb_array_length(r->'path')>0
            AND NOT EXISTS (SELECT FROM jsonb_array_elements(r->'path') p
                            WHERE maple_policy.identifier(p) IS NOT TRUE)
        ) IS NOT TRUE
    ) OR EXISTS (
        SELECT FROM jsonb_array_elements($3) g GROUP BY g HAVING count(*)>1
    ) OR EXISTS (
        SELECT FROM jsonb_array_elements($4) r GROUP BY r HAVING count(*)>1
    ) OR EXISTS (
        SELECT FROM jsonb_array_elements($4) r GROUP BY r->'method',r->'path'
        HAVING count(DISTINCT (r->'classification'))>1
    ) THEN
        RAISE EXCEPTION 'INVALID_POLICY';
    END IF;
    INSERT INTO maple_policy.changes(author,principal,base,grants,rules,expires)
        SELECT session_user,session_user::regrole,$2,$3,$4,
               clock_timestamp()+make_interval(secs => __RETENTION__)
          FROM maple_policy.state WHERE tenant=$1 AND version=$2 AND version>0
        RETURNING id INTO change_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'POLICY_CONFLICT';
    END IF;
    RETURN change_id;
END
$$;

CREATE FUNCTION maple_policy.inspect(text,uuid)
RETURNS TABLE(author name, base bigint, grants jsonb, rules jsonb, status text)
LANGUAGE sql SECURITY DEFINER STRICT SET search_path=pg_catalog,pg_temp AS $$
    SELECT c.author,c.base,c.grants,c.rules,
           CASE WHEN c.approved THEN 'approved'
                WHEN NOT c.approved THEN 'rejected' ELSE 'pending' END
      FROM maple_policy.changes c, maple_policy.state s
     WHERE c.id=$2 AND s.tenant=$1 AND maple_policy.is_reviewer() IS NOT NULL
       AND c.expires>clock_timestamp()
$$;

CREATE FUNCTION maple_policy.decide(text,uuid,boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER STRICT SET search_path=pg_catalog,pg_temp AS $$
DECLARE
    draft maple_policy.changes%ROWTYPE;
BEGIN
    IF maple_policy.is_reviewer() IS NOT TRUE THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    SELECT c.* INTO draft FROM maple_policy.changes c
        WHERE c.id=$2 AND c.approved IS NULL AND c.principal<>session_user::regrole
          AND c.author<>session_user FOR UPDATE;
    IF NOT FOUND OR NOT EXISTS (SELECT FROM maple_policy.state WHERE tenant=$1) THEN
        RAISE EXCEPTION 'CHANGE_UNAVAILABLE';
    END IF;
    IF $3 THEN
        -- Same row lock and version predicate as Phase 10 publish/acknowledge.
        UPDATE maple_policy.state SET version=version+1,
               grants=draft.grants, rules=draft.rules
         WHERE tenant=$1 AND version=draft.base;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'POLICY_CONFLICT';
        END IF;
    END IF;
    -- Check expiry after lock waits. Failure rolls publication back too.
    UPDATE maple_policy.changes SET reviewer=session_user, approved=$3
        WHERE id=$2 AND expires>clock_timestamp();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'CHANGE_UNAVAILABLE';
    END IF;
    RETURN true;
END
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA maple_policy FROM PUBLIC;
"""


class PolicyChanges:
    """Thread-safe client for one tenant. Only the trusted owner provisions logins."""

    def __init__(self, db: Database, *, tenant: str) -> None:
        self._authority = PolicyAuthority(db, tenant=tenant)
        self._tenant = tenant
        self._db = db

    def install(self, *, retention_seconds: int = 86400) -> None:
        """Install once after Phase 10. Schedule maintain even when idle."""
        if type(retention_seconds) is not int or not 0 < retention_seconds < 2**31:
            raise ValueError("Expected positive 32-bit retention")
        with self._db._transaction() as cur:
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute(
                "SELECT 1 FROM maple_policy.state WHERE tenant=%s", (self._tenant,)
            )
            if not cur.fetchone():
                raise DurableError("POLICY_UNAVAILABLE")
            # PostgreSQL function bodies cannot take DDL bind parameters.
            cur.execute(_SCHEMA.replace("__RETENTION__", str(retention_seconds)))

    def assign(self, user: str, *, reviewer: bool) -> None:
        """Assign one restricted login, replacing its previous operator role."""
        if type(user) is not str or not re.fullmatch("[a-z_][a-z0-9_]{0,62}", user):
            raise ValueError("Expected a lowercase PostgreSQL login")
        if type(reviewer) is not bool:
            raise ValueError("Expected a boolean role")
        with self._db._transaction() as cur:
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute(
                """
                INSERT INTO maple_policy.operators(principal, reviewer)
                SELECT r.oid,%s FROM pg_roles r, pg_namespace n, maple_policy.state s
                WHERE n.nspname='maple_policy' AND n.nspowner=current_user::regrole
                  AND s.tenant=%s AND r.rolname=%s AND r.rolcanlogin
                  AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
                           OR r.rolreplication OR r.rolbypassrls)
                  AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
                  AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
                  AND NOT has_schema_privilege(r.oid,n.oid,'CREATE')
                  AND NOT has_function_privilege(r.oid,
                      'maple_policy.acknowledge(text,bigint,text,boolean)','EXECUTE')
                  AND NOT EXISTS (
                    SELECT FROM pg_class t WHERE t.relnamespace=n.oid AND t.relkind='r'
                    AND (has_table_privilege(r.oid,t.oid,
                            'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
                      OR has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE')
                      OR (t.relname<>'state' AND
                          has_any_column_privilege(r.oid,t.oid,'SELECT')))
                  )
                ON CONFLICT(principal) DO UPDATE SET reviewer=excluded.reviewer
            """,
                (reviewer, self._tenant, user),
            )
            if cur.rowcount != 1:
                raise DurableError("INVALID_GRANT")
            cur.execute(f'GRANT USAGE ON SCHEMA maple_policy TO "{user}"')
            cur.execute(f'GRANT SELECT ON maple_policy.state TO "{user}"')
            cur.execute(f'GRANT EXECUTE ON FUNCTION maple_policy.inspect TO "{user}"')
            grant, revoke = ("decide", "propose") if reviewer else ("propose", "decide")
            cur.execute(
                f'REVOKE EXECUTE ON FUNCTION maple_policy.{revoke} FROM "{user}"'
            )
            cur.execute(f'GRANT EXECUTE ON FUNCTION maple_policy.{grant} TO "{user}"')

    def current(self) -> tuple[int, tuple[Grant, ...], tuple[Rule, ...]]:
        """Read the validated Phase 10 publication."""
        return self._authority.current()

    def propose(
        self,
        *,
        expected_version: int,
        grants: tuple[Grant, ...],
        rules: tuple[Rule, ...],
    ) -> str:
        """Submit an immutable replacement for a published policy."""
        if type(expected_version) is not int or expected_version <= 0:
            raise ValueError("Expected an initialized policy version")
        _validate(expected_version + 1, grants, rules)
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT maple_policy.propose(%s,%s,%s,%s)::text",
                (
                    self._tenant,
                    expected_version,
                    json.dumps(grants, default=asdict),
                    json.dumps(rules, default=asdict),
                ),
            )
            return str(cur.fetchone()[0])

    def inspect(
        self, change: str
    ) -> tuple[str, int, tuple[Grant, ...], tuple[Rule, ...], str]:
        """Retrieve the immutable contents and current review status."""
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT author,base,grants,rules,status "
                "FROM maple_policy.inspect(%s,%s)",
                (self._tenant, change),
            )
            row = cur.fetchone()
        if not row:
            raise DurableError("CHANGE_UNAVAILABLE")
        author, base, assignments, routes, status = row
        grants = tuple(Grant(**item) for item in assignments)
        rules = tuple(Rule(**{**item, "path": tuple(item["path"])}) for item in routes)
        _validate(base + 1, grants, rules)
        return author, base, grants, rules, status

    def decide(self, change: str, *, approve: bool) -> None:
        """Close one independent review and atomically publish on approval."""
        if type(approve) is not bool:
            raise ValueError("Expected a boolean decision")
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT maple_policy.decide(%s,%s,%s)", (self._tenant, change, approve)
            )
            if cur.fetchone()[0] is not True:
                raise DurableError("CHANGE_UNAVAILABLE")

    def maintain(self) -> int:
        """Purge expired proposals as owner."""
        with self._db._transaction() as cur:
            cur.execute(
                """
                DELETE FROM maple_policy.changes USING maple_policy.state
                WHERE tenant=%s AND expires<=statement_timestamp()
            """,
                (self._tenant,),
            )
            return int(cur.rowcount)
