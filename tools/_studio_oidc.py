"""Single-identity OIDC for a public loopback client with pinned issuer settings."""

from __future__ import annotations

import hashlib
import re
import secrets
from base64 import urlsafe_b64encode
from contextlib import closing
from dataclasses import dataclass
from http.client import HTTPException, HTTPSConnection
from threading import Lock
from time import monotonic
from urllib.parse import SplitResult, urlencode, urlsplit

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from maple._http_contract import decode_object

_KEYS = {
    "issuer",
    "authorization_endpoint",
    "token_endpoint",
    "client_id",
    "subject",
    "public_key",
    "kid",
}
_ORIGIN = re.compile(r"http://(?:127\.0\.0\.1|localhost|\[::1\]):([1-9][0-9]{0,4})")
_BINDING = re.compile("[a-f0-9]{64}")
_MAX_PENDING = 32
_TTL_SECONDS = 300
_MAX_RESPONSE = 65536
_TIMEOUT_SECONDS = 5


def _endpoint(value: str) -> SplitResult:
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.port == 0
        or not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]+)?", url.netloc)
        or not re.fullmatch(r"[^?#\\\s]+", value)
        or not value.isascii()
    ):
        raise ValueError(
            "Expected an absolute HTTPS URL without credentials, query or fragment"
        )
    return url


@dataclass(frozen=True)
class _Pending:
    origin: str
    binding: str
    nonce: str
    verifier: str
    expires: float


class OIDC:
    """Thread-safe login requests for a single configured MFA identity."""

    def __init__(self, config: dict[str, str]) -> None:
        if (
            not isinstance(config, dict)
            or config.keys() != _KEYS
            or any(
                not isinstance(v, str)
                or not v.strip()
                or len(v) > 16384
                or (k != "public_key" and (not v.isprintable() or v != v.strip()))
                for k, v in config.items()
            )
        ):
            raise ValueError("Invalid Studio OIDC settings")
        _endpoint(config["issuer"])
        _endpoint(config["authorization_endpoint"])
        self._token_url = _endpoint(config["token_endpoint"])
        try:
            key = serialization.load_pem_public_key(
                config["public_key"].encode("ascii")
            )
        except (ValueError, UnsupportedAlgorithm) as exc:
            raise ValueError("Invalid OIDC public key") from exc
        if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
            raise ValueError("Expected an RSA public key of at least 2048 bits")
        try:
            import jwt
        except ImportError as exc:
            raise ValueError("Studio OIDC requires the security extra") from exc
        self._jwt = jwt
        self._key = key
        self._config = config.copy()
        self._lock = Lock()
        self._pending: dict[str, _Pending] = {}

    def begin(self, origin: str, binding: str) -> str:
        """Create a five-minute request or raise ValueError for invalid local input."""
        match = isinstance(origin, str) and _ORIGIN.fullmatch(origin)
        if (
            not match
            or int(match[1]) > 65535
            or not isinstance(binding, str)
            or not _BINDING.fullmatch(binding)
        ):
            raise ValueError("Invalid OIDC origin or tab binding")
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(32)
        challenge = (
            urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        with self._lock:
            now = monotonic()
            self._pending = {k: v for k, v in self._pending.items() if v.expires > now}
            if len(self._pending) >= _MAX_PENDING:
                self._pending.pop(next(iter(self._pending)))
            self._pending[state] = _Pending(
                origin, binding, nonce, verifier, now + _TTL_SECONDS
            )
        query = urlencode(
            dict(
                response_type="code",
                scope="openid",
                client_id=self._config["client_id"],
                redirect_uri=origin + "/auth/callback",
                state=state,
                nonce=nonce,
                code_challenge=challenge,
                code_challenge_method="S256",
            )
        )
        return self._config["authorization_endpoint"] + "?" + query

    def finish(self, origin: str, binding: str, code: str, state: str) -> bool:
        """Consume state before I/O, denying all provider and validation failures."""
        if not isinstance(state, str) or len(state) != 43:
            return False
        with self._lock:
            request = self._pending.pop(state, None)
        if (
            not request
            or request.expires <= monotonic()
            or request.origin != origin
            or not isinstance(binding, str)
            or not _BINDING.fullmatch(binding)
            or not secrets.compare_digest(request.binding, binding)
            or not isinstance(code, str)
            or not re.fullmatch(r"[!-~]{1,4096}", code)
        ):
            return False
        try:
            token = self._exchange(origin + "/auth/callback", code, request.verifier)
            return (
                self._validate(token, request.nonce) and monotonic() < request.expires
            )
        except (
            OSError,
            HTTPException,
            self._jwt.PyJWTError,
            ValueError,
            TypeError,
            OverflowError,
            RecursionError,
        ):
            return False

    def _exchange(self, redirect_uri: str, code: str, verifier: str) -> str:
        # Direct HTTPS deliberately bypasses proxy settings and never follows redirects.
        url = self._token_url
        body = urlencode(
            dict(
                grant_type="authorization_code",
                client_id=self._config["client_id"],
                code=code,
                redirect_uri=redirect_uri,
                code_verifier=verifier,
            )
        )
        conn = HTTPSConnection(url.hostname or "", url.port, timeout=_TIMEOUT_SECONDS)
        try:
            conn.request(
                "POST",
                url.path or "/",
                body,
                {"Content-Type": "application/x-www-form-urlencoded"},
            )
            with closing(conn.getresponse()) as response:
                if response.status != 200:
                    raise ValueError("Token request rejected")
                data = response.read(_MAX_RESPONSE + 1)
        finally:
            conn.close()
        if len(data) > _MAX_RESPONSE:
            raise ValueError("Token response too large")
        result = decode_object(data, max_depth=8)
        token = result.get("id_token")
        if "error" in result or not isinstance(token, str):
            raise ValueError("Missing ID token")
        return token

    def _validate(self, token: str, nonce: str) -> bool:
        cfg = self._config
        client = cfg["client_id"]
        decoded = self._jwt.PyJWT().decode_complete(
            token,
            self._key,
            algorithms=["RS256"],
            audience=client,
            issuer=cfg["issuer"],
            options={"require": ["exp", "iat", "iss", "sub", "aud"]},
        )
        claims = decoded["payload"]
        aud = claims["aud"]
        amr = claims.get("amr")
        return (
            decoded["header"].get("kid") == cfg["kid"]
            and claims["iss"] == cfg["issuer"]
            and claims["sub"] == cfg["subject"]
            and type(claims["iat"]) is int
            and type(claims["exp"]) is int
            and 0 < claims["iat"] < claims["exp"]
            and (not isinstance(aud, list) or len(aud) == 1 or "azp" in claims)
            and claims.get("azp", client) == client
            and claims.get("nonce") == nonce
            and isinstance(amr, list)
            and all(isinstance(v, str) for v in amr)
            and "mfa" in amr
        )
