# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Owner-configured recovery of coordination checkpoints after grant removal."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .db import Database, DurableError

__all__ = ["Succession", "configure_successor", "install_succession"]

_SQL = """
CREATE TABLE IF NOT EXISTS maple_v1.succession_rules (
    workspace text,
    item text,
    kind text NOT NULL DEFAULT 'work' CHECK (kind='work'),
    since_version bigint NOT NULL,
    enabled boolean NOT NULL DEFAULT true,
    previous text NOT NULL,
    successor text NOT NULL CHECK (successor <> previous),
    PRIMARY KEY (workspace,item),
    FOREIGN KEY (workspace,kind,item,since_version)
        REFERENCES maple_v1.coordination_versions(workspace,kind,item,version)
);
CREATE INDEX IF NOT EXISTS succession_scan
    ON maple_v1.succession_rules(workspace,successor,item);
REVOKE ALL ON maple_v1.succession_rules FROM PUBLIC;

CREATE OR REPLACE FUNCTION maple_v1.recover_work(ws text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE
    recovered jsonb;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed'
        OR NOT allowed(ws,'worker','coordination')
        OR NOT has_function_privilege(session_user,
            'maple_v1.coordinate(text,text,text,text,text,text)','EXECUTE')
        OR NOT EXISTS (SELECT FROM pg_roles WHERE rolname=session_user AND rolcanlogin)
    THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;

    -- A missing grant cannot be row-locked. Exclude concurrent regrant,
    -- then recheck authority with a fresh snapshot after any lock wait.
    LOCK TABLE grants IN SHARE MODE;
    IF NOT EXISTS (
        SELECT FROM grants WHERE principal=session_user::text AND workspace=ws
            AND role_name='worker' AND capability='coordination'
    ) THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    WITH eligible AS (
        SELECT r.item, v.version, v.value
        FROM succession_rules r
        CROSS JOIN LATERAL (
            SELECT version,owner,value FROM coordination_versions
            WHERE workspace=ws AND kind='work' AND item=r.item
            ORDER BY version DESC LIMIT 1
        ) v
        WHERE r.workspace=ws AND r.successor=session_user::text
            AND r.enabled AND v.owner=r.previous
            AND NOT EXISTS (
                SELECT FROM grants WHERE principal=r.previous AND workspace=ws
                    AND role_name='worker' AND capability='coordination'
            )
            -- A handoff away and back starts a different assignment.
            AND NOT EXISTS (
                SELECT FROM coordination_versions WHERE workspace=ws
                    AND kind='work' AND item=r.item AND version>r.since_version
                    AND owner<>r.previous
            )
        ORDER BY r.item LIMIT 32 FOR UPDATE OF r SKIP LOCKED
    ), claimed AS (
        INSERT INTO coordination_versions(workspace,kind,item,version,actor,owner,value)
            SELECT ws,'work',item,version+1,session_user,session_user,value
            FROM eligible
            ON CONFLICT DO NOTHING RETURNING item
    )
    SELECT coalesce(jsonb_agg(item ORDER BY item),'[]'::jsonb)
        INTO recovered FROM claimed;
    RETURN recovered;
END $$;
REVOKE ALL ON FUNCTION maple_v1.recover_work(text) FROM PUBLIC;
"""


def _require_owner(cur: Any) -> None:
    cur.execute("SET LOCAL search_path=pg_catalog,maple_v1,pg_temp")
    cur.execute(
        "SELECT 1 FROM pg_namespace WHERE nspname='maple_v1' "
        "AND nspowner=current_user::regrole"
    )
    if not cur.fetchone():
        raise DurableError("UNTRUSTED_SCHEMA")


def install_succession(db: Database) -> None:
    """Install as schema owner after install_coordination, before grants."""
    with db._transaction() as cur:
        cur.execute("SELECT pg_catalog.pg_advisory_xact_lock(182731109)")
        _require_owner(cur)
        cur.execute(_SQL)


def configure_successor(
    owner_db: Database, workspace: str, key: str, previous: str, successor: str
) -> None:
    """Set or replace one assignment's rule while both logins have grants."""
    if (
        previous == successor
        or not all(
            isinstance(name, str) and re.fullmatch("[a-z_][a-z0-9_]{0,62}", name)
            for name in (previous, successor)
        )
        or not isinstance(workspace, str)
        or not re.fullmatch("[A-Za-z0-9_-]{1,100}", workspace)
        or not isinstance(key, str)
        or not re.fullmatch("[A-Za-z0-9_.:-]{1,128}", key)
    ):
        raise DurableError("INVALID_OPERATION")
    with owner_db._transaction() as cur:
        _require_owner(cur)
        cur.execute(
            """SELECT g.principal FROM grants g JOIN pg_roles r
                ON r.rolname::text=g.principal
            WHERE g.workspace=%s AND g.principal IN (%s,%s)
                AND role_name='worker' AND capability='coordination'
                AND r.rolcanlogin AND has_schema_privilege(r.oid,'maple_v1','USAGE')
                AND has_function_privilege(r.oid,
                    'maple_v1.coordinate(text,text,text,text,text,text)','EXECUTE')
                AND (g.principal<>%s OR has_function_privilege(r.oid,
                    'maple_v1.recover_work(text)','EXECUTE'))
            FOR SHARE OF g""",
            (workspace, previous, successor, successor),
        )
        if len(cur.fetchall()) != 2:
            raise DurableError("FORBIDDEN")
        cur.execute(
            """INSERT INTO succession_rules
                (workspace,item,since_version,previous,successor)
            SELECT workspace,item,version,owner,%s FROM (
                SELECT workspace,item,version,owner FROM coordination_versions
                WHERE workspace=%s AND kind='work' AND item=%s
                ORDER BY version DESC LIMIT 1
            ) latest WHERE owner=%s
            ON CONFLICT (workspace,item) DO UPDATE
                SET since_version=excluded.since_version,previous=excluded.previous,
                    successor=excluded.successor,enabled=true
            RETURNING item""",
            (successor, workspace, key, previous),
        )
        if not cur.fetchone():
            raise DurableError("STALE_VERSION")


@dataclass(frozen=True)
class Succession:
    """Thread-safe scanner. Each call uses an independent transaction."""

    db: Database
    workspace: str

    def recover(self) -> list[str]:
        """Claim up to 32 eligible assignments and return newly claimed keys."""
        if not isinstance(self.workspace, str) or not re.fullmatch(
            "[A-Za-z0-9_-]{1,100}", self.workspace
        ):
            raise DurableError("FORBIDDEN")
        return list(self.db.call("recover_work", self.workspace))
