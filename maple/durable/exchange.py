# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in durable requests between distinct PostgreSQL logins."""

from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator

from .client import encode
from .db import Database, DurableError

__all__ = ["Exchange", "Request", "Status", "install_exchange"]


_REQUEST_ID = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"

_SQL = """
CREATE TABLE IF NOT EXISTS maple_v1.mail_requests (
    request_id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
    workspace text NOT NULL CHECK (workspace ~ '^[A-Za-z0-9_-]{1,100}$'),
    sender text NOT NULL,
    submission_key text NOT NULL CHECK (submission_key ~ '^[A-Za-z0-9_.:-]{1,128}$'),
    recipient text NOT NULL CHECK (recipient <> sender),
    payload jsonb NOT NULL CHECK (octet_length(payload::text)<=65536),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    result jsonb CHECK (octet_length(result::text)<=65536),
    replied_at timestamptz,
    CHECK ((result IS NULL) = (replied_at IS NULL)),
    UNIQUE (workspace,sender,submission_key)
);
REVOKE ALL ON maple_v1.mail_requests FROM PUBLIC;
CREATE INDEX IF NOT EXISTS mail_pending ON maple_v1.mail_requests
    (workspace,recipient,created_at,request_id) WHERE result IS NULL;

CREATE TABLE IF NOT EXISTS maple_v1.mail_limits (
    workspace text PRIMARY KEY CHECK (workspace ~ '^[A-Za-z0-9_-]{1,100}$'),
    pending_limit integer CHECK (pending_limit > 0)
);
REVOKE ALL ON maple_v1.mail_limits FROM PUBLIC;

CREATE OR REPLACE FUNCTION maple_v1.exchange(
    ws text, op text, k text, target text, body text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE
    actor text := session_user;
    rid text;
    value jsonb;
    answer jsonb;
    capacity integer;
BEGIN
    -- Hold grants through commit, before locking any request.
    PERFORM 1 FROM grants WHERE principal=actor AND workspace=ws
        AND role_name='worker' AND capability='continuity_mail' FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    IF op='submit' THEN
        IF coalesce(k,'') !~ '^[A-Za-z0-9_.:-]{1,128}$' THEN
            RAISE EXCEPTION 'INVALID_OPERATION';
        END IF;
        PERFORM 1 FROM grants g JOIN pg_roles r ON r.rolname::text=g.principal
            WHERE g.workspace=ws AND g.principal=target AND target<>actor
            AND g.role_name='worker' AND g.capability='continuity_mail'
            AND r.rolcanlogin AND has_schema_privilege(r.oid,'maple_v1','USAGE')
            AND has_function_privilege(r.oid,
                'maple_v1.exchange(text,text,text,text,text)','EXECUTE')
            FOR SHARE OF g;
        IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        value := checked_json(body);
        INSERT INTO mail_requests(workspace,sender,submission_key,recipient,payload)
            VALUES(ws,actor,k,target,value)
            ON CONFLICT (workspace,sender,submission_key) DO NOTHING
            RETURNING request_id INTO rid;
        IF NOT FOUND THEN
            -- READ COMMITTED sees the winning insert in the next statement.
            SELECT request_id INTO rid FROM mail_requests
                WHERE workspace=ws AND sender=actor AND submission_key=k
                AND recipient=target AND payload=value;
            IF NOT FOUND THEN RAISE EXCEPTION 'KEY_CONFLICT'; END IF;
            RETURN to_jsonb(rid);
        END IF;
        -- A shared lock keeps unlimited workspaces concurrent. Fence even
        -- the first configuration against transactions with old snapshots.
        PERFORM 1 FROM mail_limits WHERE workspace=ws AND pending_limit IS NULL
            FOR SHARE;
        IF NOT FOUND THEN
            -- Write a row version: a lock alone could leave REPEATABLE READ
            -- counting from a stale snapshot after another admission.
            INSERT INTO mail_limits AS limits(workspace) VALUES(ws)
                ON CONFLICT (workspace) DO UPDATE
                SET pending_limit=limits.pending_limit
                RETURNING pending_limit INTO capacity;
            -- Count after serialization, including our tentative insert.
            IF capacity IS NOT NULL AND EXISTS (
                SELECT FROM mail_requests WHERE workspace=ws AND result IS NULL
                OFFSET capacity LIMIT 1
            ) THEN
                RAISE EXCEPTION 'MAILBOX_FULL';
            END IF;
        END IF;
        RETURN to_jsonb(rid);
    ELSIF op='pending' THEN
        RETURN (SELECT coalesce(jsonb_agg(page ORDER BY created_at,request_id),'[]')
            FROM (SELECT request_id,sender,payload,created_at FROM mail_requests
                WHERE workspace=ws AND recipient=actor AND result IS NULL
                ORDER BY created_at,request_id LIMIT 32) page);
    END IF;
    IF coalesce(k,'') COLLATE "C" !~
        '^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' THEN
        RAISE EXCEPTION 'INVALID_OPERATION';
    END IF;
    IF op='status' THEN
        SELECT result INTO answer FROM mail_requests
            WHERE workspace=ws AND request_id=k AND sender=actor;
        IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        RETURN jsonb_build_object('replied',answer IS NOT NULL,'result',answer);
    ELSIF op='reply' THEN
        SELECT result INTO answer FROM mail_requests
            WHERE workspace=ws AND request_id=k AND recipient=actor FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        value := checked_json(body);
        -- Only SQL NULL means pending. JSON null is a completed reply.
        IF answer IS NULL THEN
            UPDATE mail_requests SET result=value,replied_at=clock_timestamp()
                WHERE request_id=k;
        ELSIF answer<>value THEN
            RAISE EXCEPTION 'REPLY_CONFLICT';
        END IF;
        RETURN NULL;
    END IF;
    RAISE EXCEPTION 'INVALID_OPERATION';
END $$;
REVOKE ALL ON FUNCTION maple_v1.exchange(text,text,text,text,text) FROM PUBLIC;
"""


@contextmanager
def _owner_transaction(db: Database) -> Iterator[Any]:
    with db._transaction() as cur:
        cur.execute("SELECT pg_catalog.pg_advisory_xact_lock(182731109)")
        cur.execute(
            "SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='maple_v1' "
            "AND nspowner=current_user::pg_catalog.regrole"
        )
        if not cur.fetchone():
            raise DurableError("UNTRUSTED_SCHEMA")
        cur.execute("SET LOCAL search_path=pg_catalog,maple_v1,pg_temp")
        yield cur


def install_exchange(db: Database) -> None:
    """Install as schema owner after Database.install(), preserving mail limits."""
    with _owner_transaction(db) as cur:
        cur.execute(_SQL)


def _set_pending_limit(db: Database, workspace: str, limit: int | None) -> None:
    """Owner-only preview. None restores unlimited admission without removing mail."""
    _check(workspace, r"[A-Za-z0-9_-]{1,100}")
    if limit is not None and (type(limit) is not int or not 1 <= limit < 2**31):
        raise DurableError("INVALID_OPERATION")
    with _owner_transaction(db) as cur:
        cur.execute(
            "INSERT INTO maple_v1.mail_limits(workspace,pending_limit) "
            "VALUES(%s,%s) ON CONFLICT (workspace) DO UPDATE "
            "SET pending_limit=excluded.pending_limit",
            (workspace, limit),
        )


@dataclass(frozen=True)
class Request:
    """A detached pending request. Mutable payloads belong to the caller."""

    request_id: str
    sender: str
    payload: object = field(repr=False)


@dataclass(frozen=True)
class Status:
    """A detached sender receipt. Check replied even when result is None."""

    replied: bool
    result: object = field(repr=False)


def _check(value: str, pattern: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise DurableError("INVALID_OPERATION")


@dataclass(frozen=True)
class Exchange:
    """Thread-safe. Each operation uses a fresh authenticated transaction."""

    db: Database
    workspace: str

    def __post_init__(self) -> None:
        _check(self.workspace, r"[A-Za-z0-9_-]{1,100}")

    def submit(self, key: str, recipient: str, payload: object) -> str:
        """Return the stable request ID for this sender, workspace and key."""
        _check(key, r"[A-Za-z0-9_.:-]{1,128}")
        _check(recipient, r"[a-z_][a-z0-9_]{0,62}")
        rid: str = self.db.call(
            "exchange", self.workspace, "submit", key, recipient, encode(payload)
        )
        return rid

    def pending(self) -> tuple[Request, ...]:
        """Read the first 32 unanswered requests without claiming them."""
        page = self.db.call("exchange", self.workspace, "pending", "", "", "")
        return tuple(Request(r["request_id"], r["sender"], r["payload"]) for r in page)

    def reply(self, request_id: str, value: object) -> None:
        """Record one reply. Identical retries succeed without mutation."""
        _check(request_id, _REQUEST_ID)
        self.db.call("exchange", self.workspace, "reply", request_id, "", encode(value))

    def status(self, request_id: str) -> Status:
        """Recover a receipt as the original sender."""
        _check(request_id, _REQUEST_ID)
        data = self.db.call("exchange", self.workspace, "status", request_id, "", "")
        return Status(data["replied"], data["result"])
