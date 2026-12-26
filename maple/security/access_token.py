# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# maple/security/access_token.py
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Single-tenant, certificate-bound access tokens for the enterprise listener."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from threading import Lock
from time import time
from typing import Callable, Mapping

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

__all__ = ["AccessTokens", "Identity"]

_MAX_TOKEN_BYTES = 16384
_MAX_LIFETIME_SECONDS = 900
_SCOPE = re.compile(r"[a-z][a-z0-9_.-]{0,63}:[a-z][a-z0-9_.-]{0,63}")


@dataclass(frozen=True)
class Identity:
    """Verified subject and client claims, before host authorization."""

    tenant: str
    subject: str
    client_id: str
    token_id: str
    scopes: tuple[str, ...]
    expires_at: int


def is_identifier(value: object) -> bool:
    """Shared exact identifier syntax for actors, token metadata and policy."""
    return (
        type(value) is str
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value) is not None
    )


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def _invalid_constant(value: str) -> None:
    raise ValueError


def _object(data: bytes) -> dict[str, object]:
    result = json.loads(
        data.decode("utf-8"),
        object_pairs_hook=_unique,
        parse_constant=_invalid_constant,
    )
    if not isinstance(result, dict):
        raise ValueError
    return result


def _encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _header(token: str) -> str:
    if type(token) is not str or len(token) > _MAX_TOKEN_BYTES:
        raise ValueError
    header, payload, signature = token.split(".")
    for segment in (header, payload, signature):
        if not segment or _encode(base64.urlsafe_b64decode(segment + "===")) != segment:
            raise ValueError
    fields = _object(base64.urlsafe_b64decode(header + "==="))
    kid = _identifier(fields["kid"])
    if fields != {"alg": "RS256", "typ": "at+jwt", "kid": kid}:
        raise ValueError
    return kid


def _identifier(value: object) -> str:
    if not isinstance(value, str) or not is_identifier(value):
        raise ValueError
    return value


def _scopes(value: object) -> tuple[str, ...]:
    if not isinstance(value, str):
        raise ValueError
    scopes = tuple(value.split(" "))
    if (
        len(scopes) > 64
        or len(set(scopes)) != len(scopes)
        or not all(_SCOPE.fullmatch(s) for s in scopes)
    ):
        raise ValueError
    return scopes


class AccessTokens:
    """Thread-safe verifier. The synchronous active callback must bound its own I/O."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        tenant: str,
        keys: Mapping[str, RSAPublicKey],
        active: Callable[[str, str], bool],
    ) -> None:
        if not all(
            type(v) is str and re.fullmatch(r"[!-~]{1,2048}", v)
            for v in (issuer, audience)
        ):
            raise ValueError("invalid issuer or audience")
        if not is_identifier(tenant) or not callable(active):
            raise ValueError("invalid tenant or token status provider")
        try:
            from jwt.api_jws import decode_complete
        except ImportError as exc:
            raise ValueError("access tokens require the security extra") from exc
        self._decode = decode_complete
        self._issuer = issuer
        self._audience = audience
        self._tenant = tenant
        self._active = active
        self._lock = Lock()
        self.replace_keys(keys)

    def replace_keys(self, keys: Mapping[str, RSAPublicKey]) -> None:
        """Replace pins atomically or raise ValueError and retain existing pins."""
        if not isinstance(keys, Mapping):
            raise ValueError("invalid key mapping")
        pins = dict(keys)
        if not pins or not all(
            is_identifier(kid)
            and isinstance(key, RSAPublicKey)
            and key.key_size >= 2048
            for kid, key in pins.items()
        ):
            raise ValueError("invalid RSA pins")
        with self._lock:
            self._keys = pins

    def verify(self, token: str, peer_der: bytes) -> Identity:
        """Use the authenticated TLS leaf DER. All denials surface as ValueError."""
        try:
            if type(peer_der) is not bytes or not peer_der:
                raise ValueError
            kid = _header(token)
            with self._lock:
                key = self._keys[kid]
            # Verify the JWS before decoding the payload with duplicate detection.
            signed = self._decode(token, key, algorithms=["RS256"])
            identity = self._identity(_object(signed["payload"]), peer_der)
            if self._active(self._tenant, identity.token_id) is not True:
                raise ValueError
            # The provider may block while a key rotates or the token expires.
            with self._lock:
                if self._keys.get(kid) != key or time() >= identity.expires_at:
                    raise ValueError
            return identity
        except Exception:
            # Keep provider details and raw input out of the public exception.
            raise ValueError("invalid access token") from None

    def _identity(self, claims: dict[str, object], peer_der: bytes) -> Identity:
        if (
            claims["iss"] != self._issuer
            or claims["aud"] != self._audience
            or claims["tenant"] != self._tenant
        ):
            raise ValueError
        confirmation = claims["cnf"]
        if not isinstance(confirmation, dict) or set(confirmation) != {"x5t#S256"}:
            raise ValueError
        if not hmac.compare_digest(
            confirmation["x5t#S256"], _encode(hashlib.sha256(peer_der).digest())
        ):
            raise ValueError
        issued, expires = claims["iat"], claims["exp"]
        start = claims.get("nbf", issued)
        if (
            type(issued) is not int
            or type(expires) is not int
            or type(start) is not int
        ):
            raise ValueError
        now = time()
        if not (
            0 <= issued <= now < expires <= issued + _MAX_LIFETIME_SECONDS
            and 0 <= start <= now
        ):
            raise ValueError
        return Identity(
            self._tenant,
            _identifier(claims["sub"]),
            _identifier(claims["client_id"]),
            _identifier(claims["jti"]),
            _scopes(claims["scope"]),
            expires,
        )
