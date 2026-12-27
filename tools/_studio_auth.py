"""Process-local Studio authentication. Share one instance per class across handlers."""

from __future__ import annotations

import base64
import re
import secrets
import time
from collections import deque
from threading import Lock
from typing import Mapping

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.twofactor.totp import TOTP

_STEP_SECONDS = 30
_IDLE_SECONDS = 900
_ABSOLUTE_SECONDS = 28800
_WINDOW_SECONDS = 60
_MAX_ATTEMPTS = 5
_USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}")


def _password_ok(password: object) -> bool:
    return (
        isinstance(password, str)
        and 12 <= len(password) <= 256
        and password.isprintable()
        and not password.isspace()
    )


def _derive(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode())


def create_local(username: str, password: str, secret: bytes) -> dict[str, str]:
    """Enroll with a caller-generated random 160-bit authenticator key."""
    if not isinstance(username, str) or not _USERNAME.fullmatch(username):
        raise ValueError("Invalid Studio username")
    if not _password_ok(password):
        raise ValueError("Use 12 to 256 printable characters for the Studio password")
    if not isinstance(secret, bytes) or len(secret) != 20:
        raise ValueError("Expected a 20-byte Studio authenticator key")
    salt = secrets.token_bytes(16)
    return {
        "username": username,
        "salt": salt.hex(),
        "digest": _derive(password, salt).hex(),
        "secret": base64.b32encode(secret).decode("ascii"),
    }


class LocalCredentials:
    """Thread-safe verifier for one operator, accepting only the current step."""

    def __init__(self, config: Mapping[str, object]) -> None:
        if not isinstance(config, dict) or config.keys() != {
            "username",
            "salt",
            "digest",
            "secret",
        }:
            raise ValueError("Invalid Studio local settings")
        username, salt = config["username"], config["salt"]
        digest, secret = config["digest"], config["secret"]
        if not (
            isinstance(username, str)
            and _USERNAME.fullmatch(username)
            and isinstance(salt, str)
            and re.fullmatch(r"[0-9a-f]{32}", salt)
            and isinstance(digest, str)
            and re.fullmatch(r"[0-9a-f]{64}", digest)
            and isinstance(secret, str)
            and re.fullmatch(r"[A-Z2-7]{32}", secret)
        ):
            raise ValueError("Invalid Studio local credentials")
        self.username = username
        self._salt = bytes.fromhex(salt)
        self._digest = bytes.fromhex(digest)
        self._totp = TOTP(base64.b32decode(secret), 6, hashes.SHA1(), _STEP_SECONDS)
        self._last_step = -1
        self._lock = Lock()

    def verify(self, username: object, password: object, code: object) -> bool:
        """Consume the current time step only when every factor matches."""
        if not (
            isinstance(username, str)
            and _USERNAME.fullmatch(username)
            and isinstance(password, str)
            and _password_ok(password)
            and isinstance(code, str)
            and re.fullmatch("[0-9]{6}", code)
        ):
            return False
        # Serialize costly scrypt allocations and the check-and-consume operation.
        with self._lock:
            user_ok = secrets.compare_digest(username, self.username)
            password_ok = secrets.compare_digest(
                _derive(password, self._salt), self._digest
            )
            now = int(time.time())
            step = now // _STEP_SECONDS
            if step <= self._last_step:
                return False
            code_ok = secrets.compare_digest(self._totp.generate(now), code.encode())
            if not (user_ok and password_ok and code_ok):
                return False
            self._last_step = step
            return True


class Sessions:
    """Thread-safe single bearer session. Background reads must use touch=False."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._token = ""
        self._issued = self._active = 0.0

    def issue(self) -> str:
        with self._lock:
            self._token = secrets.token_urlsafe(32)
            self._issued = self._active = time.monotonic()
            return self._token

    def _matches(self, token: str) -> bool:
        return (
            bool(self._token)
            and isinstance(token, str)
            and len(token) == len(self._token)
            and token.isascii()
            and secrets.compare_digest(token, self._token)
        )

    def valid(self, token: str, *, touch: bool) -> bool:
        with self._lock:
            if not self._matches(token):
                return False
            now = time.monotonic()
            if (
                now - self._issued >= _ABSOLUTE_SECONDS
                or now - self._active >= _IDLE_SECONDS
            ):
                self._token = ""
                return False
            if touch:
                self._active = now
            return True

    def revoke(self, token: str) -> None:
        with self._lock:
            if self._matches(token):
                self._token = ""


class Attempts:
    """Thread-safe sliding window shared by all callers, independent of username."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._times: deque[float] = deque()

    def allow(self) -> bool:
        with self._lock:
            now = time.monotonic()
            while self._times and now - self._times[0] >= _WINDOW_SECONDS:
                self._times.popleft()
            if len(self._times) >= _MAX_ATTEMPTS:
                return False
            self._times.append(now)
            return True
