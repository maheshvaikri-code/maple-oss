# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# tests/security/test_access_token.py
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Credential boundary tests with ephemeral signing keys."""

from __future__ import annotations

import base64
import hashlib
import json
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from maple.security.access_token import AccessTokens, Identity

jwt = pytest.importorskip("jwt")
NOW = 1750000000
PEER = b"trusted TLS peer DER fixture"
THUMB = base64.urlsafe_b64encode(hashlib.sha256(PEER).digest()).rstrip(b"=").decode()
HEADERS = {"kid": "one", "typ": "at+jwt"}
CLAIMS = {
    "iss": "https://issuer.local",
    "aud": "maple",
    "tenant": "acme",
    "sub": "alice",
    "client_id": "app",
    "jti": "token-1",
    "iat": NOW,
    "exp": NOW + 900,
    "scope": "runs:read runs:write",
    "cnf": {"x5t#S256": THUMB},
}


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def config(key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.setattr("maple.security.access_token.time", lambda: NOW)
    return dict(
        issuer=CLAIMS["iss"],
        audience="maple",
        tenant="acme",
        keys={"one": key.public_key()},
        active=Mock(return_value=True),
    )


def sign(key: rsa.RSAPrivateKey, **claims: object) -> str:
    token = jwt.encode({**CLAIMS, **claims}, key, algorithm="RS256", headers=HEADERS)
    assert isinstance(token, str)
    return token


@pytest.mark.parametrize(
    "change",
    [
        {"issuer": ""},
        {"audience": "a b"},
        {"tenant": "*"},
        {"active": None},
        {"keys": {}},
        {"keys": {"bad id": None}},
        {"keys": {"one": b"secret"}},
    ],
)
def test_invalid_configuration(config: dict, change: dict) -> None:
    with pytest.raises(ValueError):
        AccessTokens(**{**config, **change})


@pytest.mark.parametrize("claim", CLAIMS)
def test_missing_claim(key: rsa.RSAPrivateKey, config: dict, claim: str) -> None:
    payload = CLAIMS.copy()
    del payload[claim]
    with pytest.raises(ValueError):
        AccessTokens(**config).verify(jwt.encode(payload, key, "RS256", HEADERS), PEER)
    config["active"].assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        {"iss": "https://issuer"},
        {"aud": ["maple"]},
        {"aud": "other"},
        {"tenant": "other"},
        {"sub": " alice"},
        {"client_id": "x" * 129},
        {"jti": 1},
        {"iat": True},
        {"iat": NOW + 1},
        {"iat": NOW - 1},
        {"exp": NOW},
        {"exp": str(NOW + 1)},
        {"exp": NOW + 901},
        {"nbf": NOW + 1},
        {"nbf": None},
        {"scope": "runs:*"},
        {"scope": "*"},
        {"scope": "runs:read runs:read"},
        {"scope": "runs:read  runs:write"},
        {"scope": "runs:read\n"},
        {"scope": " ".join(f"runs:s{i}" for i in range(65))},
        {"cnf": {"x5t#S256": THUMB, "jwk": {}}},
        {"cnf": None},
    ],
)
def test_invalid_claim(key: rsa.RSAPrivateKey, config: dict, change: dict) -> None:
    with pytest.raises(ValueError):
        AccessTokens(**config).verify(sign(key, **change), PEER)
    config["active"].assert_not_called()


@pytest.mark.parametrize(
    "headers",
    [
        {"kid": "one"},
        {"typ": "at+jwt"},
        {**HEADERS, "crit": ["remote"]},
        {**HEADERS, "kid": "two"},
        {**HEADERS, "jku": "https://invalid"},
    ],
)
def test_header_profile(key: rsa.RSAPrivateKey, config: dict, headers: dict) -> None:
    with pytest.raises(ValueError):
        AccessTokens(**config).verify(jwt.encode(CLAIMS, key, "RS256", headers), PEER)
    config["active"].assert_not_called()


def test_malformed_and_mismatched(key: rsa.RSAPrivateKey, config: dict) -> None:
    verifier = AccessTokens(**config)
    signed = sign(key)
    duplicate = b'{"sub":"bob",' + json.dumps(CLAIMS).encode()[1:]
    for token in [
        "",
        "a.b.c",
        "x" * 17000,
        signed + "=",
        signed + "\n",
        jwt.api_jws.encode(duplicate, key, algorithm="RS256", headers=HEADERS),
        jwt.encode(CLAIMS, key, "RS512", HEADERS),
        jwt.encode(CLAIMS, b"a" * 32, "HS256", HEADERS),
    ]:
        with pytest.raises(ValueError, match="^invalid access token$"):
            verifier.verify(token, PEER)
    for peer in (b"", b"other"):
        with pytest.raises(ValueError):
            verifier.verify(signed, peer)
    config["active"].assert_not_called()


def test_revocation_per_request(key: rsa.RSAPrivateKey, config: dict) -> None:
    verifier = AccessTokens(**config)
    signed = sign(key, nbf=NOW)
    assert verifier.verify(signed, PEER) == Identity(
        "acme", "alice", "app", "token-1", ("runs:read", "runs:write"), NOW + 900
    )
    config["active"].assert_called_once_with("acme", "token-1")
    config["active"].side_effect = [False, 1, None, RuntimeError("private details")]
    for _ in range(4):
        with pytest.raises(ValueError, match="^invalid access token$"):
            verifier.verify(signed, PEER)
    assert config["active"].call_count == 5


def test_atomic_replacement(key: rsa.RSAPrivateKey, config: dict) -> None:
    verifier = AccessTokens(**config)
    config["keys"].clear()
    replacement = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(ValueError):
        invalid: dict = {"one": replacement.public_key(), "bad": key}
        verifier.replace_keys(invalid)
    assert verifier.verify(sign(key), PEER).subject == "alice"

    def rotate(tenant: str, token_id: str) -> bool:
        verifier.replace_keys({"one": replacement.public_key()})
        return True

    config["active"].side_effect = rotate
    with pytest.raises(ValueError):
        verifier.verify(sign(key), PEER)
    config["active"].side_effect = None
    with pytest.raises(ValueError):
        verifier.verify(sign(key), PEER)
    assert verifier.verify(sign(replacement), PEER).subject == "alice"


def test_expiry_during_revocation_check(
    key: rsa.RSAPrivateKey, config: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "maple.security.access_token.time", Mock(side_effect=[NOW, NOW + 900])
    )
    with pytest.raises(ValueError):
        AccessTokens(**config).verify(sign(key), PEER)
    config["active"].assert_called_once()


def test_missing_security_extra(config: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "jwt.api_jws", None)
    with pytest.raises(ValueError, match="security extra"):
        AccessTokens(**config)
