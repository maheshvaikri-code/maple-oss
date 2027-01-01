# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Read-only workspace evidence for a trusted operator with full table access."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from .db import Database, DurableError

# Hash the complete composite, including timestamps and historical versions.
# JSONB alone would conflate an absent SQL result with a stored JSON null.
_ROWS = {
    "grants": """
        SELECT jsonb_build_array(g, p.rolcanlogin) AS body
        FROM maple_v1.grants g LEFT JOIN pg_roles p ON p.rolname::text=g.principal
        WHERE g.workspace=%s
    """,
    "runs": """
        SELECT body FROM (
            SELECT workspace, to_jsonb(v) AS body FROM maple_v1.runs v
            UNION ALL
            SELECT workspace, jsonb_build_array('guard_runs', g, g.checkpoint IS NULL)
            FROM maple_v1.guard_runs g
        ) AS combined WHERE workspace=%s
    """,
    "tasks": """
        SELECT jsonb_build_array(t, t.output IS NULL) AS body
        FROM maple_v1.tasks t JOIN maple_v1.runs r USING(run_id)
        WHERE r.workspace=%s
    """,
    "events": """
        SELECT body FROM (
            SELECT workspace, to_jsonb(v) AS body FROM maple_v1.events v
            JOIN maple_v1.runs r USING(run_id)
            UNION ALL
            SELECT workspace, jsonb_build_array('guard_events', g)
            FROM maple_v1.guard_events g
        ) AS combined WHERE workspace=%s
    """,
    "definitions": """
        SELECT body FROM (
            SELECT workspace, to_jsonb(v) AS body FROM maple_v1.definitions v
            UNION ALL
            SELECT workspace, jsonb_build_array('guard_plans', g)
            FROM maple_v1.guard_plans g
        ) AS combined WHERE workspace=%s
    """,
    "capacity": """
        SELECT body FROM (
            SELECT workspace, to_jsonb(c) AS body FROM maple_v1.capacity c
            UNION ALL
            SELECT workspace, jsonb_build_array('mail_limit', m)
            FROM maple_v1.mail_limits m WHERE pending_limit IS NOT NULL
        ) AS limits WHERE workspace=%s
    """,
    "mail": """
        SELECT jsonb_build_array(m, m.result IS NULL) AS body
        FROM maple_v1.mail_requests m WHERE workspace=%s
    """,
    "coordination": """
        SELECT to_jsonb(c) AS body FROM maple_v1.coordination_versions c
        WHERE workspace=%s
    """,
    "succession": """
        SELECT to_jsonb(s) AS body FROM maple_v1.succession_rules s WHERE workspace=%s
    """,
}
# Only fixed SQL fragments enter the cursor template. Bind workspace at execution.
_CURSOR = """
    DECLARE inventory_rows NO SCROLL CURSOR FOR
    SELECT sha256(convert_to(body::text,'UTF8')) FROM ({}) AS records ORDER BY 1
"""
_QUERIES = {name: _CURSOR.format(sql) for name, sql in _ROWS.items()}
CATEGORIES = tuple(_QUERIES)


# Preserve the original categories and byte representation outside enrollment.
_RELEASE_ROWS = {
    "definitions": """
        SELECT jsonb_build_array('production_workspaces', w,
            pg_get_triggerdef(t.oid), t.tgenabled, pg_get_functiondef(t.tgfoid),
            pg_get_functiondef('maple_v1.production_control(text,text,text,text,text)'::regprocedure),
            pg_get_functiondef('maple_v1.production_status(text,text,text)'::regprocedure))
        FROM maple_v1.production_workspaces w CROSS JOIN pg_trigger t
        WHERE w.workspace=%s AND t.tgrelid='maple_v1.guard_runs'::regclass
          AND t.tgname='production_admit'
        UNION ALL
        SELECT jsonb_build_array('production_routines',
            pg_get_functiondef(to_regprocedure('maple_v1.production_summary(text,text,text)')),
            pg_get_functiondef(to_regprocedure('maple_v1.production_login(text,text)')))
        WHERE to_regprocedure('maple_v1.production_login(text,text)') IS NOT NULL
        UNION ALL
        SELECT jsonb_build_array('production_releases', r)
        FROM maple_v1.production_releases r WHERE r.workspace=%s
        """,
    "events": """
        SELECT jsonb_build_array('production_history', h)
        FROM maple_v1.production_history h WHERE h.workspace=%s
        """,
}


_RELEASE_QUERIES = {
    name: _CURSOR.format(" UNION ALL ".join((_ROWS[name], extra)))
    for name, extra in _RELEASE_ROWS.items()
}


def _enrolled(cur: Any, workspace: str) -> bool:
    cur.execute("""
        SELECT to_regclass('maple_v1.production_workspaces') IS NOT NULL,
               to_regclass('maple_v1.production_releases') IS NOT NULL,
               to_regclass('maple_v1.production_history') IS NOT NULL
    """)
    tables = cur.fetchone()
    if not any(tables):
        return False
    if not all(tables):
        raise DurableError("INVALID_ADMISSION")
    cur.execute(
        "SELECT 1 FROM maple_v1.production_workspaces WHERE workspace=%s", (workspace,)
    )
    if not cur.fetchone():
        return False
    # tgtype 5 means row-level AFTER INSERT. Never accept a filtered trigger.
    cur.execute("""
        SELECT 1 FROM pg_trigger
        WHERE tgrelid='maple_v1.guard_runs'::regclass
          AND tgname='production_admit' AND tgenabled IN ('O','A')
          AND tgfoid=to_regprocedure('maple_v1.production_admit()')
          AND (to_regprocedure('maple_v1.production_login(text,text)') IS NULL)
            = (to_regprocedure('maple_v1.production_summary(text,text,text)') IS NULL)
          AND tgtype=5 AND tgqual IS NULL AND NOT tgisinternal
    """)
    if not cur.fetchone():
        raise DurableError("INVALID_ADMISSION")
    return True


def validate_workspace(workspace: str) -> None:
    if not isinstance(workspace, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,100}", workspace
    ):
        raise DurableError("INVALID_WORKSPACE")


def _digest(cur: Any, query: str, workspace: str) -> tuple[int, str]:
    # Sort fixed-width hashes in binary order, independent of database collation.
    # pg8000 buffers each result set, so batch on the server side.
    cur.execute(query, (workspace,) * query.count("%s"))
    count = 0
    digest = hashlib.sha256()
    while True:
        cur.execute("FETCH FORWARD 512 FROM inventory_rows")
        rows = cur.fetchall()
        if not rows:
            break
        count += len(rows)
        for (value,) in rows:
            digest.update(value)
    cur.execute("CLOSE inventory_rows")
    return count, digest.hexdigest()


def inventory(db: Database, workspace: str) -> dict[str, tuple[int, str]]:
    """Count and fingerprint all durable categories in one consistent snapshot."""
    validate_workspace(workspace)
    with db._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cur.execute("SET LOCAL search_path = pg_catalog, pg_temp")
        cur.execute("SET LOCAL row_security = off")  # Fail on filtered visibility.
        cur.execute("SET LOCAL TIME ZONE 'UTC'")
        cur.execute("SET LOCAL bytea_output = 'hex'")
        cur.execute("SELECT maple_v1.allowed(%s,'operator')", (workspace,))
        if not cur.fetchone()[0]:
            raise DurableError("FORBIDDEN")
        queries = _QUERIES.copy()
        if _enrolled(cur, workspace):
            queries.update(_RELEASE_QUERIES)
        return {name: _digest(cur, sql, workspace) for name, sql in queries.items()}
