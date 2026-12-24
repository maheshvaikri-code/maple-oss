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
    "runs": "SELECT to_jsonb(r) AS body FROM maple_v1.runs r WHERE workspace=%s",
    "tasks": """
        SELECT jsonb_build_array(t, t.output IS NULL) AS body
        FROM maple_v1.tasks t JOIN maple_v1.runs r USING(run_id)
        WHERE r.workspace=%s
    """,
    "events": """
        SELECT to_jsonb(e) AS body
        FROM maple_v1.events e JOIN maple_v1.runs r USING(run_id)
        WHERE r.workspace=%s
    """,
    "definitions": """
        SELECT to_jsonb(d) AS body FROM maple_v1.definitions d WHERE workspace=%s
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


def validate_workspace(workspace: str) -> None:
    if not isinstance(workspace, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,100}", workspace
    ):
        raise DurableError("INVALID_WORKSPACE")


def _digest(cur: Any, query: str, workspace: str) -> tuple[int, str]:
    # Sort fixed-width hashes in binary order, independent of database collation.
    # pg8000 buffers each result set, so batch on the server side.
    cur.execute(query, (workspace,))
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
        return {name: _digest(cur, sql, workspace) for name, sql in _QUERIES.items()}
