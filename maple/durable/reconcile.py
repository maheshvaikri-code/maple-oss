# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Independent client and access checks for externally fenced recovery (ADR-178)."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from ._inventory import validate_workspace
from .db import Database, DurableError, invalid_text
from .exchange import _REQUEST_ID

__all__ = ["reconcile"]

_MAX_BYTES = 1 << 20
_MAX_ROWS = 4096
_LOGIN = r"[a-z_][a-z0-9_]{0,62}"


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _receipts(rows: list[dict[str, Any]], *, mail: bool) -> None:
    actor, identifier = ("sender", "request_id") if mail else ("principal", "run_id")
    fields = {actor, identifier, "submission_key"}
    if mail:
        fields.update(("recipient", "replied"))
    keys = set()
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or row.keys() != fields:
            raise ValueError
        key = row["submission_key"]
        if (
            not re.fullmatch(_LOGIN, row[actor])
            or not re.fullmatch(_REQUEST_ID, row[identifier])
            or row[identifier] in ids
            or (row[actor], key) in keys
            or not isinstance(key, str)
            or not key.strip()
            or len(key) > 200
            or invalid_text(key)
        ):
            raise ValueError
        if mail and (
            not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", key)
            or not re.fullmatch(_LOGIN, row["recipient"])
            or row["recipient"] == row[actor]
            or type(row["replied"]) is not bool
        ):
            raise ValueError
        keys.add((row[actor], key))
        ids.add(row[identifier])


def _grants(rows: list[dict[str, Any]]) -> None:
    seen = set()
    logins: dict[str, bool] = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {
            "principal",
            "role",
            "capability",
            "login",
        }:
            raise ValueError
        principal, role, cap = row["principal"], row["role"], row["capability"]
        if (
            not re.fullmatch(_LOGIN, principal)
            or type(row["login"]) is not bool
            or logins.setdefault(principal, row["login"]) != row["login"]
            or role not in ("worker", "operator", "submitter", "approver")
            or (role == "worker" and not re.fullmatch(r"[A-Za-z0-9_@.-]{1,160}", cap))
            or (role != "worker" and cap != "")
            or (principal, role, cap) in seen
        ):
            raise ValueError
        seen.add((principal, role, cap))


def _verify(workspace: str, reference: bytes, pin: str) -> str:
    validate_workspace(workspace)
    if (
        type(reference) is not bytes
        or len(reference) > _MAX_BYTES
        or type(pin) is not str
        or hashlib.sha256(reference).hexdigest() != pin
    ):
        raise DurableError("UNTRUSTED_EVIDENCE")
    try:
        text = reference.decode("utf-8")
        data = json.loads(text, object_pairs_hook=_unique)
        if (
            not isinstance(data, dict)
            or data.keys()
            != {"version", "workspace", "cutover", "runs", "mail", "grants"}
            or type(data["version"]) is not int
            or data["version"] != 1
            or data["workspace"] != workspace
            or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", data["cutover"])
            or any(
                not isinstance(data[k], list) or len(data[k]) > _MAX_ROWS
                for k in ("runs", "mail", "grants")
            )
            or not (data["runs"] or data["mail"])
            or not data["grants"]
        ):
            raise ValueError
        _receipts(data["runs"], mail=False)
        _receipts(data["mail"], mail=True)
        _grants(data["grants"])
        return text
    except (TypeError, ValueError, RecursionError):
        raise DurableError("INVALID_EVIDENCE") from None


# Join on the receipt primary keys. Only discrepancy flags leave PostgreSQL.
_CHECK = """
WITH batch AS (SELECT %s::jsonb AS doc, %s::text AS ws),
runs AS (
    SELECT r.run_id FROM batch,
    jsonb_to_recordset(doc->'runs') x(run_id text, principal text, submission_key text)
    LEFT JOIN maple_v1.runs r ON r.workspace=(SELECT ws FROM batch)
        AND (r.run_id,r.principal,r.submission_key)
            =(x.run_id,x.principal,x.submission_key)
), mail AS (
    SELECT m.request_id, x.replied, m.result IS NOT NULL AS answered FROM batch,
    jsonb_to_recordset(doc->'mail') x(request_id text, sender text,
        submission_key text, recipient text, replied boolean)
    LEFT JOIN maple_v1.mail_requests m ON m.workspace=(SELECT ws FROM batch)
        AND (m.request_id,m.sender,m.submission_key,m.recipient)
            =(x.request_id,x.sender,x.submission_key,x.recipient)
), policy AS (
    SELECT x.* FROM batch, jsonb_to_recordset(doc->'grants')
        x(principal text, role text, capability text, login boolean)
), actual AS (
    SELECT g.principal,g.role_name AS role,g.capability,p.rolcanlogin AS login
    FROM maple_v1.grants g LEFT JOIN pg_roles p ON p.rolname::text=g.principal
    WHERE g.workspace=(SELECT ws FROM batch)
)
SELECT EXISTS (SELECT FROM policy FULL JOIN actual
               USING(principal,role,capability,login)
               WHERE policy.principal IS NULL OR actual.principal IS NULL),
       EXISTS (SELECT FROM mail WHERE request_id IS NULL),
       EXISTS (SELECT FROM mail WHERE replied AND NOT answered),
       EXISTS (SELECT FROM runs WHERE run_id IS NULL)
"""


def reconcile(
    db: Database, workspace: str, reference: bytes, *, expected_sha256: str
) -> tuple[str, ...]:
    """Check a pinned v1 batch against one read-only snapshot.

    Return sorted differing categories or raise DurableError on invalid inputs,
    access or database failure. See docs/reconcile.md for custody and fencing.
    """
    text = _verify(workspace, reference, expected_sha256)
    with db._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cur.execute("SET LOCAL search_path = pg_catalog, pg_temp")
        cur.execute("SET LOCAL row_security = off")
        cur.execute("SELECT maple_v1.allowed(%s,'operator')", (workspace,))
        if not cur.fetchone()[0]:
            raise DurableError("FORBIDDEN")
        cur.execute(_CHECK, (text, workspace))
        names = ("grants", "mail", "replies", "runs")
        return tuple(name for name, changed in zip(names, cur.fetchone()) if changed)
