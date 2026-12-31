"""Shared access for the disposable Web lab. Only the trusted host uses this API."""

import hashlib
import re
import secrets
from collections.abc import Callable
from typing import Any

from maple.durable import Database

_Grant = tuple[str, str, str]
_ACTIONS = {
    "runner": ("read", "submit", "branch"),
    "reviewer": ("read", "decide"),
    "operator": ("read", "revoke", "dispatch"),
}
_KNOWN = frozenset(action for actions in _ACTIONS.values() for action in actions)

# Version 1 is additive. On rollback leave this private schema unused.
_SCHEMA = (
    "CREATE SCHEMA IF NOT EXISTS fleet_access",
    """CREATE TABLE IF NOT EXISTS fleet_access.actors (
        tenant text CHECK (tenant ~ '^[A-Za-z0-9_.@-]{1,100}$'),
        actor text CHECK (actor ~ '^[A-Za-z0-9_.@-]{1,100}$'),
        disabled boolean NOT NULL DEFAULT false,
        PRIMARY KEY (tenant, actor)
    )""",
    """CREATE TABLE IF NOT EXISTS fleet_access.sessions (
        digest text PRIMARY KEY CHECK (digest ~ '^[a-f0-9]{64}$'),
        tenant text NOT NULL, actor text NOT NULL,
        role text NOT NULL CHECK (role IN ('runner','reviewer','operator')),
        expires_at timestamptz NOT NULL DEFAULT now()+interval '900 seconds',
        revoked boolean NOT NULL DEFAULT false,
        FOREIGN KEY (tenant, actor) REFERENCES fleet_access.actors
    )""",
    """CREATE TABLE IF NOT EXISTS fleet_access.quotas (
        tenant text, actor text,
        bucket text CHECK (bucket IN ('request','login')),
        started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        used integer NOT NULL DEFAULT 1 CHECK (used > 0),
        PRIMARY KEY (tenant, actor, bucket),
        FOREIGN KEY (tenant, actor) REFERENCES fleet_access.actors
    )""",
    """CREATE TABLE IF NOT EXISTS fleet_access.events (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        tenant text NOT NULL, actor text NOT NULL,
        action text NOT NULL,
        outcome text NOT NULL CHECK (outcome IN ('allowed','denied','limited')),
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        FOREIGN KEY (tenant, actor) REFERENCES fleet_access.actors
    )""",
    "ALTER TABLE fleet_access.events ADD COLUMN IF NOT EXISTS target text",
    "ALTER TABLE fleet_access.events ADD COLUMN IF NOT EXISTS revision bigint",
    "CREATE INDEX IF NOT EXISTS recent_events ON fleet_access.events (tenant, id DESC)",
)


def _identifier(value: str) -> None:
    if type(value) is not str or not re.fullmatch("[A-Za-z0-9_.@-]{1,100}", value):
        raise PermissionError


def _digest(token: str) -> str:
    if type(token) is not str or not re.fullmatch("[a-f0-9]{64}", token):
        raise PermissionError
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _quota(cur: Any, tenant: str, actor: str, bucket: str, limit: int) -> bool:
    # Actor lock held. The first use starts a fixed window shared by all sessions.
    cur.execute(
        """INSERT INTO fleet_access.quotas AS q (tenant,actor,bucket)
           VALUES (%s,%s,%s) ON CONFLICT (tenant,actor,bucket) DO UPDATE SET
           (started_at,used) = (SELECT
             CASE WHEN expired THEN excluded.started_at ELSE q.started_at END,
             CASE WHEN expired THEN 1 ELSE q.used+1 END
             FROM (SELECT excluded.started_at >= q.started_at + interval '1 minute'
                   AS expired) AS window_state)
           WHERE q.used < %s
              OR excluded.started_at >= q.started_at + interval '1 minute'
           RETURNING used""",
        (tenant, actor, bucket, limit),
    )
    return cur.fetchone() is not None


def _record(cur: Any, tenant: str, actor: str, action: str, outcome: str) -> None:
    cur.execute(
        "INSERT INTO fleet_access.events (tenant,actor,action,outcome) "
        "VALUES (%s,%s,%s,%s)",
        (tenant, actor, action, outcome),
    )


def record_change(
    cur: Any,
    tenant: str,
    actor: str,
    action: str,
    target: str,
    revision: int | None = None,
) -> None:
    """Record only committed administrative effects in the mutation transaction."""
    cur.execute(
        """INSERT INTO fleet_access.events
           (tenant,actor,action,outcome,target,revision)
           VALUES (%s,%s,%s,'allowed',%s,%s)""",
        (tenant, actor, action, target, revision),
    )


def _enforce(outcome: str) -> None:
    # Raise after commit so a denial cannot roll back quota or audit writes.
    if outcome == "limited":
        raise TimeoutError
    if outcome != "allowed":
        raise PermissionError


class Access:
    """Thread-safe. Revocation blocks subsequent authorizations across replicas."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def install(self) -> None:
        """Bootstrap once as the private database owner before serving requests."""
        with self._db._transaction() as cur:
            for statement in _SCHEMA:
                cur.execute(statement)

    def exchange(
        self,
        assertion: str,
        verify: Callable[[str], tuple[str, str]],
        grants: dict[tuple[str, str], _Grant],
    ) -> str:
        """Host verifier enforces assertion validity, audience, expiry and one use."""
        if type(assertion) is not str or not re.fullmatch("[!-~]{1,8192}", assertion):
            raise PermissionError
        try:
            identity = verify(assertion)
        except Exception:
            # The verifier may include the credential in its exception.
            raise PermissionError from None
        if (
            type(identity) is not tuple
            or len(identity) != 2
            or not all(
                type(v) is str and 0 < len(v) <= 512 and v.isprintable()
                for v in identity
            )
        ):
            raise PermissionError
        grant = grants.get(identity)
        if type(grant) is not tuple or len(grant) != 3:
            raise PermissionError
        tenant, actor, role = grant
        _identifier(tenant)
        _identifier(actor)
        if type(role) is not str or role not in _ACTIONS:
            raise PermissionError
        token = secrets.token_hex(32)
        with self._db._transaction() as cur:
            cur.execute(
                """INSERT INTO fleet_access.actors (tenant,actor) VALUES (%s,%s)
                   ON CONFLICT (tenant,actor) DO NOTHING""",
                (tenant, actor),
            )
            cur.execute(
                "SELECT disabled FROM fleet_access.actors "
                "WHERE tenant=%s AND actor=%s FOR NO KEY UPDATE",
                (tenant, actor),
            )
            if cur.fetchone()[0]:
                outcome = "denied"
            elif not _quota(cur, tenant, actor, "login", 30):
                outcome = "limited"
            else:
                cur.execute(
                    """INSERT INTO fleet_access.sessions (digest,tenant,actor,role)
                       VALUES (%s,%s,%s,%s)""",
                    (_digest(token), tenant, actor, role),
                )
                outcome = "allowed"
            _record(cur, tenant, actor, "login", outcome)
        _enforce(outcome)
        return token

    def authenticate(self, token: str, action: str) -> _Grant:
        """Authorize one operation. Never cache the returned binding."""
        digest = _digest(token)
        if type(action) is not str or action not in _KNOWN:
            raise PermissionError
        with self._db._transaction() as cur:
            cur.execute(
                """SELECT tenant,actor,role,disabled,revoked,expires_at
                   FROM fleet_access.sessions
                   JOIN fleet_access.actors USING (tenant,actor)
                   WHERE digest=%s FOR NO KEY UPDATE""",
                (digest,),
            )
            row = cur.fetchone()
            if row is not None:
                tenant, actor, role, disabled, revoked, expires = row
                cur.execute("SELECT clock_timestamp()")
                if disabled or revoked or expires <= cur.fetchone()[0]:
                    outcome = "denied"
                elif not _quota(cur, tenant, actor, "request", 600):
                    outcome = "limited"
                else:
                    outcome = "allowed" if action in _ACTIONS[role] else "denied"
                _record(cur, tenant, actor, action, outcome)
        if row is None:
            raise PermissionError
        _enforce(outcome)
        return tenant, actor, role

    def revoke(self, token: str) -> None:
        """End a single session. Repeated logout is harmless."""
        digest = _digest(token)
        with self._db._transaction() as cur:
            cur.execute(
                """UPDATE fleet_access.sessions SET revoked=true
                   WHERE digest=%s AND NOT revoked RETURNING tenant,actor""",
                (digest,),
            )
            if row := cur.fetchone():
                _record(cur, row[0], row[1], "logout", "allowed")

    def revoke_actor(
        self, tenant: str, actor: str, *, operator: str | None = None
    ) -> None:
        """Operator only. Disable existing and future logins in this lab."""
        _identifier(tenant)
        _identifier(actor)
        with self._db._transaction() as cur:
            cur.execute(
                """INSERT INTO fleet_access.actors (tenant,actor,disabled)
                   VALUES (%s,%s,true) ON CONFLICT (tenant,actor)
                   DO UPDATE SET disabled=true""",
                (tenant, actor),
            )
            record_change(cur, tenant, operator or actor, "revoke_actor", actor)

    def audit(self, tenant: str) -> list[dict[str, Any]]:
        """Newest 200 access decisions for a host-authorized tenant."""
        _identifier(tenant)
        with self._db._transaction() as cur:
            cur.execute(
                """SELECT actor,action,outcome,created_at,target,revision
                   FROM fleet_access.events
                   WHERE tenant=%s ORDER BY id DESC LIMIT 200""",
                (tenant,),
            )
            return [
                dict(
                    tenant=tenant,
                    actor=a,
                    action=b,
                    outcome=c,
                    at=t.isoformat(),
                    target=target,
                    revision=rev,
                )
                for a, b, c, t, target, rev in cur.fetchall()
            ]
