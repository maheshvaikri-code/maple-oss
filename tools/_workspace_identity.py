"""Process-local enterprise lab sessions for server-assigned accounts (ADR 262)."""

import hashlib
import json
import secrets
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from tools._studio_oidc import OIDC
from tools._workspace_team import MEMBERS, TENANTS

_ACCOUNTS = {f"{tenant}.{member}" for tenant in TENANTS for member in MEMBERS}
_ENDPOINTS = ("issuer", "authorization_endpoint", "token_endpoint")
_MAX_SESSIONS = 128
_SESSION_SECONDS = 15 * 60
_BEGIN = {"account", "binding"}
_FINISH = _BEGIN | {"code", "state"}


class Identity:
    """Thread-safe OIDC flows and fixed-lifetime sessions for one gateway."""

    def __init__(self, config: dict[str, dict[str, str]]) -> None:
        if not isinstance(config, dict) or not config or not config.keys() <= _ACCOUNTS:
            raise ValueError("Expected configured Workspace accounts")
        self._clients: dict[str, OIDC] = {}
        provider = None
        subjects: set[str] = set()
        for account, settings in config.items():
            client = OIDC(settings)
            if any(
                urlsplit(settings[field]).hostname != "127.0.0.1"
                for field in _ENDPOINTS
            ):
                raise ValueError("Workspace OIDC requires loopback HTTPS")
            current = {k: v for k, v in settings.items() if k != "subject"}
            if provider is not None and current != provider:
                raise ValueError("Expected one pinned Workspace provider")
            provider = current
            if settings["subject"] in subjects:
                raise ValueError("Duplicate Workspace subject")
            subjects.add(settings["subject"])
            self._clients[account] = client
        self.fingerprint = hashlib.sha256(
            json.dumps(config, sort_keys=True).encode()
        ).hexdigest()
        self._lock = Lock()
        self._sessions: dict[str, tuple[str, float]] = {}

    def _client(self, body: dict[str, str], fields: set[str]) -> tuple[str, OIDC]:
        if (
            not isinstance(body, dict)
            or body.keys() != fields
            or any(not isinstance(value, str) or not value for value in body.values())
        ):
            raise ValueError("Invalid Workspace login fields")
        account = body["account"]
        client = self._clients.get(account)
        if client is None:
            raise PermissionError
        return account, client

    def begin(self, origin: str, body: dict[str, str]) -> dict[str, str]:
        _, client = self._client(body, _BEGIN)
        return {"url": client.begin(origin, body["binding"])}

    def finish(self, origin: str, body: dict[str, str]) -> dict[str, str]:
        account, client = self._client(body, _FINISH)
        if not client.finish(origin, body["binding"], body["code"], body["state"]):
            raise PermissionError
        key = secrets.token_hex(32)
        with self._lock:
            now = monotonic()
            self._sessions = {k: v for k, v in self._sessions.items() if v[1] > now}
            if len(self._sessions) >= _MAX_SESSIONS:
                raise PermissionError
            self._sessions[key] = (account, now + _SESSION_SECONDS)
        return {"key": key}

    def _account(self, key: str) -> str:
        """Called under the session lock for both lookup and revocation."""
        if isinstance(key, str) and len(key) == 64 and key.isascii():
            for token, (account, expires) in self._sessions.items():
                if secrets.compare_digest(token, key) and expires > monotonic():
                    return account
        raise PermissionError

    def resolve(self, key: str) -> str:
        with self._lock:
            return self._account(key)

    def logout(self, key: str) -> None:
        with self._lock:
            self._account(key)
            del self._sessions[key]
