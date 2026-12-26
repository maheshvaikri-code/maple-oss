# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""In-memory credentials for trusted hosts. Never persist or log token objects."""

import inspect
import math
import sys
import time
from dataclasses import dataclass, field
from threading import Event, Lock
from typing import Callable, Dict, Optional, Tuple, Union

from .contract import ConnectError
from .gateway import _principal

__all__ = ["CredentialStore", "OAuthToken"]

_MAX_BINDINGS = 1024
_MAX_SECRET = 16384
_WAIT_SECONDS = 5


def _secret(value: str) -> None:
    if (
        type(value) is not str
        or not 0 < len(value) <= _MAX_SECRET
        or not value.isprintable()
        or not value.strip()
    ):
        raise ConnectError("invalid")


def _seconds(value: float) -> float:
    if type(value) not in (int, float) or not 0 <= value <= sys.float_info.max:
        raise ConnectError("invalid")
    return float(value)


@dataclass(frozen=True)
class OAuthToken:
    """Immutable access and refresh pair with absolute Unix expiry in seconds."""

    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: float

    def __post_init__(self) -> None:
        _secret(self.access_token)
        _secret(self.refresh_token)
        _seconds(self.expires_at)


_Refresh = Callable[[str, str, str], OAuthToken]
_Key = Tuple[str, str]


@dataclass(repr=False)
class _Binding:
    value: Union[str, OAuthToken]
    refresh: Optional[_Refresh] = None
    pending: Optional[Event] = None


class CredentialStore:
    """Thread-safe Gateway resolver for up to 1024 (tenant, alias) pairs.

    Use Connect identifiers and printable nonblank secrets up to 16384 characters.
    Invalid input raises ConnectError('invalid'). Capacity and resolution errors
    raise ConnectError('failed'). Hosts supply a fast Unix clock and enforce
    deadlines on synchronous callbacks. Followers wait at most five seconds.
    """

    def __init__(
        self, clock: Callable[[], float] = time.time, skew: float = 30
    ) -> None:
        if not callable(clock) or inspect.iscoroutinefunction(clock):
            raise ConnectError("invalid")
        self._clock = clock
        self._skew = _seconds(skew)
        self._lock = Lock()
        self._bindings: Dict[_Key, _Binding] = {}

    def _replace(self, key: _Key, binding: Optional[_Binding]) -> None:
        _principal(*key)
        with self._lock:
            old = self._bindings.get(key)
            if binding is None:
                self._bindings.pop(key, None)
            elif old is None and len(self._bindings) >= _MAX_BINDINGS:
                raise ConnectError("failed")
            else:
                self._bindings[key] = binding
            if old and old.pending:
                old.pending.set()

    def rotate(self, tenant: str, alias: str, secret: str) -> None:
        """Install or replace a static secret, cancelling pending renewal."""
        _secret(secret)
        self._replace((tenant, alias), _Binding(secret))

    def oauth(
        self, tenant: str, alias: str, token: OAuthToken, refresh: _Refresh
    ) -> None:
        """Install a pair and refresh(tenant, alias, refresh_token) callback.

        On exceptions or malformed responses the binding is removed to prevent
        replay. The host must recover any provider-side rotation and reinstall.
        Short-lived replacements are retained for renewal but never returned
        within the skew window.
        """
        if (
            type(token) is not OAuthToken
            or not callable(refresh)
            or inspect.iscoroutinefunction(refresh)
        ):
            raise ConnectError("invalid")
        pair = OAuthToken(token.access_token, token.refresh_token, token.expires_at)
        self._replace((tenant, alias), _Binding(pair, refresh))

    def revoke(self, tenant: str, alias: str) -> None:
        """Remove a binding if present. Already delivered secrets cannot be recalled."""
        self._replace((tenant, alias), None)

    def status(self, tenant: str, alias: str) -> Dict[str, object]:
        """Return only kind, expiry and refresh activity without resolving."""
        _principal(tenant, alias)
        with self._lock:
            binding = self._bindings.get((tenant, alias))
            if binding is None:
                return {"kind": "missing", "expires_at": None, "refreshing": False}
            token = binding.value
            return {
                "kind": "static" if isinstance(token, str) else "oauth",
                "expires_at": None if isinstance(token, str) else token.expires_at,
                "refreshing": binding.pending is not None,
            }

    def _deadline(self) -> float:
        try:
            return _seconds(self._clock()) + self._skew
        except Exception:
            # Do not attach potentially sensitive host errors to public exceptions.
            return math.inf

    def __call__(self, tenant: str, alias: str) -> str:
        """Resolve once, joining any renewal already running for this binding."""
        _principal(tenant, alias)
        key = (tenant, alias)
        deadline = self._deadline()
        with self._lock:
            binding = self._bindings.get(key)
            if binding is None:
                raise ConnectError("failed")
            token = binding.value
            if isinstance(token, str):
                return token
            if not math.isfinite(deadline):
                raise ConnectError("failed")
            pending = binding.pending
            if pending is None:
                if token.expires_at > deadline:
                    return token.access_token
                binding.pending = Event()

        if pending is None:
            self._renew(key, binding, token)
        elif not pending.wait(_WAIT_SECONDS):
            raise ConnectError("failed")

        deadline = self._deadline()
        with self._lock:
            current = binding.value
            if (
                self._bindings.get(key) is binding
                and current is not token
                and isinstance(current, OAuthToken)
                and current.expires_at > deadline
            ):
                return current.access_token
        raise ConnectError("failed")

    def _renew(self, key: _Key, binding: _Binding, token: OAuthToken) -> None:
        # Only the leader runs host code. Identity guards against revoke + reinstall.
        replacement = None
        try:
            assert binding.refresh is not None
            result = binding.refresh(*key, token.refresh_token)
            if inspect.iscoroutine(result):
                result.close()
            if type(result) is OAuthToken:
                replacement = OAuthToken(
                    result.access_token, result.refresh_token, result.expires_at
                )
        except Exception:
            # Never forward callback exceptions or their context.
            replacement = None
        finally:
            with self._lock:
                if self._bindings.get(key) is binding:
                    if replacement is None:
                        del self._bindings[key]
                    else:
                        binding.value = replacement
                assert binding.pending is not None
                binding.pending.set()
                binding.pending = None
