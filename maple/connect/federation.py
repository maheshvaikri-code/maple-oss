# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Pinned issuer access tokens for host-managed SSO sessions."""

import base64
import json
import re
from typing import Any, Dict, Mapping, Tuple

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

from .contract import ConnectError
from .control_store import _unique
from .gateway import _ID, _matches

_Binding = Tuple[str, str, str]
_Key = Tuple[str, str]
_TOKEN = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")


def _label(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 512
        and value.isascii()
        and value.isprintable()
        and " " not in value
    )


def _segment(data: str) -> Dict[str, Any]:
    raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if type(obj) is not dict:
        raise ValueError
    return obj


class Federation:
    """Map (issuer, subject, tenant) to (opaque actor, role) using pinned keys."""

    def __init__(
        self,
        audience: str,
        keys: Mapping[_Key, RSAPublicKey],
        grants: Mapping[_Binding, _Key],
    ):
        if (
            not _label(audience)
            or not isinstance(keys, Mapping)
            or not isinstance(grants, Mapping)
        ):
            raise ConnectError("invalid")
        self._audience = audience
        self._keys = dict(keys)
        self._grants = dict(grants)
        issuers = set()
        for pair, key in self._keys.items():
            if (
                type(pair) is not tuple
                or len(pair) != 2
                or not _label(pair[0])
                or not pair[0].startswith("https://")
                or not _matches(_ID, pair[1])
                or not isinstance(key, RSAPublicKey)
                or key.key_size < 2048
            ):
                raise ConnectError("invalid")
            issuers.add(pair[0])
        for binding, grant in self._grants.items():
            if (
                type(binding) is not tuple
                or len(binding) != 3
                or binding[0] not in issuers
                or not _label(binding[1])
                or not _matches(_ID, binding[2])
                or type(grant) is not tuple
                or len(grant) != 2
                or not _matches(_ID, grant[0])
                or grant[1] not in ("operator", "viewer", "auditor")
            ):
                raise ConnectError("invalid")

    def authenticate(self, token: str, tenant: str) -> _Key:
        """Verify a short-lived RS256 access token. Never trust role claims."""
        try:
            import jwt

            if (
                type(token) is not str
                or len(token) > 16384
                or not _matches(_TOKEN, token)
            ):
                raise ValueError
            header, payload, _ = token.split(".")
            info = _segment(header)
            issuer = _segment(payload)["iss"]
            if (
                set(info) != {"alg", "typ", "kid"}
                or info["typ"] != "at+jwt"
                or info["alg"] != "RS256"
                or not _matches(_ID, tenant)
                or not _label(issuer)
            ):
                raise ValueError
            claims = jwt.decode(
                token,
                self._keys[issuer, info["kid"]],
                algorithms=["RS256"],
                audience=self._audience,
                issuer=issuer,
                options={
                    "strict_aud": True,
                    "require": ["iss", "aud", "sub", "tenant", "exp", "iat", "nbf"],
                },
            )
            if (
                claims["tenant"] == tenant
                and claims["iss"] == issuer
                and claims["aud"] == self._audience
                and all(type(claims[k]) is int for k in ("iat", "nbf", "exp"))
                and claims["iat"]
                <= claims["nbf"]
                < claims["exp"]
                <= claims["iat"] + 900
            ):
                return self._grants[issuer, claims["sub"], tenant]
        except Exception:
            # Never expose token material or decoder exceptions.
            pass
        raise ConnectError("denied")
