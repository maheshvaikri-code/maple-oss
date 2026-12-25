"""Trusted host issues scoped, short-lived handles after authenticating a principal."""

import hashlib
import re
import secrets
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from typing import Any

import platform_core

from maple.durable import DurableClient


def _check_login(client: DurableClient) -> None:
    if client.db.call("allowed", client.workspace, "submitter", "") is not True:
        raise PermissionError("Missing Core grant")


@dataclass(frozen=True)
class _Grant:
    client: DurableClient
    role: str
    scope: str
    expires: float

    def __call__(self, action: str, body: dict[str, Any]) -> dict[str, Any]:
        if action == "v1/session":
            if body:
                raise ValueError
            _check_login(self.client)
            return dict(
                scope=self.scope,
                tenant=self.client.workspace,
                principal=self.client.db.user,
                role=self.role,
            )
        if body.pop("scope", None) != self.scope:
            raise PermissionError
        if action == "v1/status":
            return platform_core.status(self.client, body)
        if action != "v1/submit" or self.role != "submitter":
            raise PermissionError
        return platform_core.submit(self.client, body)


class Sessions:
    """One registry per deployment realm. Revoke blocks new work, not in-flight work."""

    def __init__(self, realm: str):
        if not re.fullmatch("[A-Za-z0-9_-]{1,100}", realm):
            raise ValueError("Expected stable deployment identifier")
        self._realm = realm
        self._lock = Lock()
        self._grants: dict[bytes, _Grant] = {}

    def issue(self, client: DurableClient, role: str, *, ttl_seconds: int = 900) -> str:
        """Return the handle once. The host owns private delivery and role policy."""
        login = client.db.user
        if (
            role not in ("reader", "submitter")
            or type(ttl_seconds) is not int
            or not 1 <= ttl_seconds <= 900
            or not re.fullmatch("[a-z_][a-z0-9_]{0,62}", login)
            or not re.fullmatch("[A-Za-z0-9_-]{1,100}", client.workspace)
        ):
            raise ValueError("Invalid session grant")
        _check_login(client)
        scope = hashlib.sha256(
            f"{self._realm}/{client.workspace}/{login}".encode()
        ).hexdigest()
        token = secrets.token_hex(32)
        with self._lock:
            now = monotonic()
            self._grants = {k: v for k, v in self._grants.items() if v.expires > now}
            if len(self._grants) >= 256:
                raise RuntimeError("Session capacity reached")
            self._grants[hashlib.sha256(token.encode()).digest()] = _Grant(
                client, role, scope, now + ttl_seconds
            )
        return token

    def revoke(self, token: str) -> None:
        with self._lock:
            self._grants.pop(hashlib.sha256(token.encode()).digest(), None)

    def authenticate(self, token: str) -> _Grant | None:
        key = hashlib.sha256(token.encode()).digest()
        with self._lock:
            grant = self._grants.get(key)
            if grant and monotonic() < grant.expires:
                return grant
            self._grants.pop(key, None)
            return None
