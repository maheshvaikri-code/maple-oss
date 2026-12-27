"""Administrator custody for the dedicated native Studio directory."""

from __future__ import annotations

import hashlib
import re
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Any, Iterator

from tools._studio_auth import LocalCredentials
from tools._studio_directory import Conflict
from tools._studio_native import NativeDirectory


def _fingerprint(actor: str, settings: dict) -> str:
    credentials = LocalCredentials(settings)
    if actor != "admin:" + credentials.username.lower():
        raise ValueError("Administrator profile mismatch")
    # Reserve the authenticator independently of the password verifier.
    # Changing a password or username cannot turn one seed into two approvers.
    seed = hashlib.sha256(settings["secret"].encode("ascii")).hexdigest()
    material = settings["salt"] + settings["digest"] + settings["secret"]
    return seed + hashlib.sha256(material.encode("ascii")).hexdigest()


def _expiry(cur: Any, actor: str, fingerprint: str) -> int:
    cur.execute(
        """SELECT expires FROM administrators
           WHERE actor=%s AND fingerprint=%s AND NOT revoked
             AND (expires=0 OR expires>extract(epoch FROM clock_timestamp()))""",
        (actor, fingerprint),
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("Administrator unavailable")
    return int(row[0])


class Custody(NativeDirectory):
    """One process binds one administrator before accepting any requests."""

    def __init__(self, path: Path, tenant: str, *, create: bool = False) -> None:
        self._binding: tuple[str, str, int] | None = None
        self._bind_lock = Lock()
        super().__init__(path, tenant, create=create)

    @property
    def emergency_until(self) -> int:
        return self._binding[2] if self._binding else 0

    @property
    def emergency(self) -> bool:
        return self.emergency_until > 0

    def require_maintenance(self) -> None:
        if self._binding is not None:
            raise ValueError("Use a separate maintenance process")

    def register(self, actor: str, settings: dict, *, minutes: int = 0) -> None:
        """Reserve a profile permanently. A positive duration grants containment only."""
        self.require_maintenance()
        if type(minutes) is not int or not 0 <= minutes <= 30:
            raise ValueError("Invalid emergency duration")
        fingerprint = _fingerprint(actor, settings)
        with self._cursor(write=True) as cur:
            cur.execute(
                """INSERT INTO administrators(actor,fingerprint,expires)
                   VALUES (%s,%s,CASE WHEN %s THEN
                     floor(extract(epoch FROM clock_timestamp()))::bigint + %s
                     ELSE 0 END) ON CONFLICT DO NOTHING""",
                (actor, fingerprint, bool(minutes), minutes * 60),
            )
            if cur.rowcount != 1:
                raise Conflict("Administrator or profile already reserved")
            cur.execute(
                """INSERT INTO audit(at,actor,action,target)
                   VALUES (floor(extract(epoch FROM clock_timestamp()))::bigint,
                           'maintenance',%s,%s)""",
                ("register_emergency" if minutes else "register_admin", actor),
            )

    def revoke_admin(self, actor: str) -> None:
        self.require_maintenance()
        if not isinstance(actor, str) or not re.fullmatch(
            r"admin:[a-z0-9][a-z0-9_.@-]{0,127}", actor
        ):
            raise ValueError("Invalid administrator")
        with self._cursor(write=True) as cur:
            cur.execute(
                "UPDATE administrators SET revoked=true WHERE actor=%s AND NOT revoked",
                (actor,),
            )
            if cur.rowcount != 1:
                raise ValueError("Administrator unavailable")
            cur.execute("DELETE FROM approvals")
            cur.execute("UPDATE state SET version=version+1")
            cur.execute(
                """INSERT INTO audit(at,actor,action,target)
                   VALUES (floor(extract(epoch FROM clock_timestamp()))::bigint,
                           'maintenance','revoke_admin',%s)""",
                (actor,),
            )

    def bind_admin(self, actor: str, settings: dict) -> None:
        fingerprint = _fingerprint(actor, settings)
        with self._bind_lock:
            self.require_maintenance()
            with self._cursor() as cur:
                expires = _expiry(cur, actor, fingerprint)
            self._binding = actor, fingerprint, expires

    @contextmanager
    def _cursor(self, *, write: bool = False) -> Iterator[Any]:
        # The native state lock serializes this check with revocation and edits.
        with super()._cursor(write=write) as cur:
            if self._binding:
                actor, fingerprint, expires = self._binding
                if _expiry(cur, actor, fingerprint) != expires:
                    raise ValueError("Administrator binding changed")
            yield cur

    def require_admin(self) -> None:
        if not self._binding:
            raise ValueError("Administrator unavailable")
        with self._cursor():
            pass

    def change(self, actor: str, version: int, command: dict) -> str:
        if self._binding:
            if actor != self._binding[0] or not isinstance(command, dict):
                raise ValueError("Administrator mismatch")
            op = command.get("op")
            if self.emergency and not (
                op == "revoke"
                or (op == "active" and command.get("active") is False)
                or (
                    op == "assign"
                    and command.get("role") == ""
                    and command.get("operator") == ""
                )
            ):
                raise ValueError("Emergency access permits containment only")
        elif actor != "scim":
            raise ValueError("Bound administrator required")
        return super().change(actor, version, command)

    def event(self, actor: str, action: str, target: str) -> None:
        if actor != (self._binding[0] if self._binding else "operator"):
            raise ValueError("Audit actor mismatch")
        super().event(actor, action, target)

    def prune(self, days: int) -> tuple[int, int, int]:
        self.require_maintenance()
        return super().prune(days)

    def open_session(self, user: str, workspace: str, operator: str, role: str) -> str:
        self.require_maintenance()
        return super().open_session(user, workspace, operator, role)

    def check(self, session: str, *, touch: bool = False) -> str:
        self.require_maintenance()
        return super().check(session, touch=touch)

    def close_session(self, session: str) -> None:
        self.require_maintenance()
        super().close_session(session)
