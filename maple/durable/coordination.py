# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in workspace memory and owned checkpoints, independent of workflow tasks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .client import encode
from .db import Database, DurableError

__all__ = ["Coordination", "Entry", "install_coordination"]


_SQL = """
CREATE TABLE IF NOT EXISTS maple_v1.coordination_versions (
    workspace text CHECK (workspace ~ '^[A-Za-z0-9_-]{1,100}$'),
    kind text CHECK (kind IN ('memory','work')),
    item text CHECK (item ~ '^[A-Za-z0-9_.:-]{1,128}$'),
    version bigint CHECK (version > 0),
    actor text NOT NULL,
    owner text,
    value jsonb NOT NULL CHECK (octet_length(value::text)<=65536),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (workspace,kind,item,version),
    CHECK ((kind='work') = (owner IS NOT NULL))
);
REVOKE ALL ON maple_v1.coordination_versions FROM PUBLIC;

CREATE OR REPLACE FUNCTION maple_v1.coordinate(
    ws text, op text, k text, expected text, body text, successor text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE
    category text;
    rev bigint;
    holder text;
    payload jsonb;
BEGIN
    -- Hold the grant through commit, including when waiting for a competing writer.
    PERFORM 1 FROM grants WHERE principal=session_user AND workspace=ws
        AND role_name='worker' AND capability='coordination' FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    IF coalesce(k,'') !~ '^[A-Za-z0-9_.:-]{1,128}$'
        OR coalesce(op,'') NOT IN ('read','write','work','checkpoint','handoff') THEN
        RAISE EXCEPTION 'INVALID_OPERATION';
    END IF;
    category := CASE WHEN op IN ('read','write') THEN 'memory' ELSE 'work' END;
    SELECT version,owner,value INTO rev,holder,payload
        FROM coordination_versions WHERE workspace=ws AND kind=category AND item=k
        ORDER BY version DESC LIMIT 1;

    IF op IN ('read','work') THEN
        IF rev IS NULL THEN RETURN NULL; END IF;
    ELSE
        IF coalesce(expected,'') !~ '^(0|[1-9][0-9]{0,18})$' THEN
            RAISE EXCEPTION 'INVALID_VERSION';
        END IF;
        IF expected <> coalesce(rev,0)::text THEN
            RAISE EXCEPTION 'STALE_VERSION';
        END IF;
        IF holder IS NOT NULL AND holder <> session_user::text THEN
            RAISE EXCEPTION 'FORBIDDEN';
        END IF;
        IF op='handoff' THEN
            IF holder IS NULL OR successor=holder
                OR coalesce(successor,'') !~ '^[a-z_][a-z0-9_]{0,62}$' THEN
                RAISE EXCEPTION 'FORBIDDEN';
            END IF;
            PERFORM 1 FROM grants g JOIN pg_roles r ON r.rolname::text=g.principal
                WHERE g.workspace=ws AND g.principal=successor AND g.role_name='worker'
                AND g.capability='coordination' AND r.rolcanlogin
                AND has_schema_privilege(r.oid,'maple_v1','USAGE')
                AND has_function_privilege(r.oid,
                    'maple_v1.coordinate(text,text,text,text,text,text)','EXECUTE')
                FOR SHARE OF g;
            IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
            holder := successor;
        ELSE
            payload := checked_json(body);
            IF op='checkpoint' THEN holder := session_user; END IF;
        END IF;
        -- Versions never disappear. The unique index serializes both creation
        -- and advancement, even if two transactions read the same snapshot.
        rev := coalesce(rev,0)+1;
        INSERT INTO coordination_versions(workspace,kind,item,version,actor,owner,value)
            VALUES(ws,category,k,rev,session_user,holder,payload)
            ON CONFLICT DO NOTHING;
        IF NOT FOUND THEN RAISE EXCEPTION 'STALE_VERSION'; END IF;
    END IF;
    RETURN jsonb_build_object('version',rev,'owner',holder,'value',payload);
END $$;
REVOKE ALL ON FUNCTION maple_v1.coordinate(text,text,text,text,text,text) FROM PUBLIC;
"""


def install_coordination(db: Database) -> None:
    """Install v1 after Database.install(), before granting participant access."""
    with db._transaction() as cur:
        cur.execute("SELECT pg_catalog.pg_advisory_xact_lock(182731109)")
        cur.execute(
            "SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='maple_v1' "
            "AND nspowner=current_user::pg_catalog.regrole"
        )
        if not cur.fetchone():
            raise DurableError("UNTRUSTED_SCHEMA")
        cur.execute("SET LOCAL search_path=pg_catalog,maple_v1,pg_temp")
        cur.execute(_SQL)


@dataclass(frozen=True)
class Entry:
    """A detached snapshot. Mutable JSON values are local to this caller."""

    version: int
    value: object = field(repr=False)
    owner: str | None


@dataclass(frozen=True)
class Coordination:
    """Thread-safe with a fresh database transaction per operation."""

    db: Database
    workspace: str

    def __post_init__(self) -> None:
        if not isinstance(self.workspace, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{1,100}", self.workspace
        ):
            raise DurableError("FORBIDDEN")

    def _call(
        self, op: str, key: str, expected: int = 0, body: str = "", successor: str = ""
    ) -> Entry | None:
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", key):
            raise DurableError("INVALID_OPERATION")
        if type(expected) is not int or not 0 <= expected < 2**63:
            raise DurableError("INVALID_VERSION")
        data = self.db.call(
            "coordinate", self.workspace, op, key, expected, body, successor
        )
        return Entry(**data) if data is not None else None

    def read(self, key: str) -> Entry | None:
        """Return the latest shared memory entry, or None if absent."""
        return self._call("read", key)

    def work(self, key: str) -> Entry | None:
        """Return the latest owned checkpoint, or None if absent."""
        return self._call("work", key)

    def write(self, key: str, value: object, *, expected: int) -> Entry:
        """Compare and swap shared memory. Zero requires an unused key."""
        return self._change("write", key, expected, encode(value))

    def checkpoint(self, key: str, value: object, *, expected: int) -> Entry:
        """Create owned work at zero, or advance as the current owner."""
        return self._change("checkpoint", key, expected, encode(value))

    def handoff(self, key: str, successor: str, *, expected: int) -> Entry:
        """Transfer the unchanged checkpoint to another authorized login."""
        if not isinstance(successor, str) or not re.fullmatch(
            r"[a-z_][a-z0-9_]{0,62}", successor
        ):
            raise DurableError("FORBIDDEN")
        return self._change("handoff", key, expected, "", successor)

    def _change(
        self, op: str, key: str, expected: int, body: str, successor: str = ""
    ) -> Entry:
        result = self._call(op, key, expected, body, successor)
        if result is None:
            raise DurableError("DATABASE_ERROR")
        return result
