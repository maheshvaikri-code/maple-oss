# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Federated access with overlapping key IDs and external principals."""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from maple.security._federation import FederatedTokens
from maple.security.access_token import AccessTokens, Identity

from .test_access_token import CLAIMS, HEADERS, NOW, PEER, sign

jwt = pytest.importorskip("jwt")
FIRST = "https://issuer.local"
SECOND = "https://other.local"


@pytest.fixture(scope="module")
def keys() -> dict[str, rsa.RSAPrivateKey]:
    return {
        issuer: rsa.generate_private_key(public_exponent=65537, key_size=2048)
        for issuer in (FIRST, SECOND)
    }


@pytest.fixture
def active() -> dict[str, Mock]:
    return {issuer: Mock(return_value=True) for issuer in (FIRST, SECOND)}


@pytest.fixture
def config(
    keys: dict[str, rsa.RSAPrivateKey],
    active: dict[str, Mock],
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    monkeypatch.setattr("maple.security.access_token.time", lambda: NOW)
    issuers = {
        issuer: AccessTokens(
            issuer=issuer,
            audience="maple",
            tenant="acme",
            keys={"one": key.public_key()},
            active=active[issuer],
        )
        for issuer, key in keys.items()
    }
    return dict(
        tenant="acme",
        audience="maple",
        issuers=issuers,
        bindings={
            (FIRST, "alice", "app"): ("alice-a", "service-a"),
            (SECOND, "alice", "app"): ("alice-b", "service-b"),
        },
    )


@pytest.mark.parametrize(
    "change",
    [
        {"audience": "elsewhere"},
        {"tenant": "foreign"},
        {"issuers": {}},
        {"issuers": {FIRST: None}},
        {"bindings": {("unknown", "alice", "app"): ("a", "b")}},
        {"bindings": {(FIRST, "*", "app"): ("a", "b")}},
        {"bindings": {(FIRST, "alice", "app"): ("a", "*")}},
        {"bindings": {(FIRST, "alice", "app"): ["a", "b"]}},
        {"bindings": {(FIRST, "alice"): ("a", "b")}},
    ],
)
def test_invalid_configuration(config: dict, change: dict) -> None:
    with pytest.raises(ValueError):
        FederatedTokens(**{**config, **change})


def test_mislabelled_issuer(config: dict) -> None:
    config["issuers"][FIRST] = config["issuers"][SECOND]
    with pytest.raises(ValueError):
        FederatedTokens(**config)


def test_untrusted_input_never_reaches_status_provider(
    keys: dict[str, rsa.RSAPrivateKey], active: dict[str, Mock], config: dict
) -> None:
    verifier = FederatedTokens(**config)
    key = keys[FIRST]
    signed = sign(key)
    duplicate = b'{"iss":"other",' + json.dumps(CLAIMS).encode()[1:]
    for token, peer in [
        (signed, b"wrong"),
        (signed + "=", PEER),
        ("x" * 17000, PEER),
        ("a.b.c", PEER),
        (jwt.api_jws.encode(duplicate, key, algorithm="RS256", headers=HEADERS), PEER),
        (sign(key, exp=NOW), PEER),
        (sign(key, exp=NOW + 901), PEER),
        (sign(key, iss=FIRST + "/"), PEER),
        (sign(key, iss=SECOND), PEER),
        (sign(key, sub="alice-a"), PEER),
        (sign(key, client_id="other"), PEER),
        (sign(key, tenant="foreign"), PEER),
        (sign(key, aud="other"), PEER),
    ]:
        with pytest.raises(ValueError, match="^invalid access token$"):
            verifier.verify(token, peer)
    for callback in active.values():
        callback.assert_not_called()


def test_explicit_binding_and_live_revocation(
    keys: dict[str, rsa.RSAPrivateKey], active: dict[str, Mock], config: dict
) -> None:
    verifier = FederatedTokens(**config)
    config["issuers"].clear()
    config["bindings"].clear()
    for issuer, suffix in [(FIRST, "a"), (SECOND, "b")]:
        signed = sign(keys[issuer], iss=issuer)
        assert verifier.verify(signed, PEER) == Identity(
            "acme",
            f"alice-{suffix}",
            f"service-{suffix}",
            "token-1",
            ("runs:read", "runs:write"),
            NOW + 900,
        )
        active[issuer].assert_called_once_with("acme", "token-1")
        active[issuer].return_value = False
        with pytest.raises(ValueError):
            verifier.verify(signed, PEER)
        assert active[issuer].call_count == 2


def test_rotate_only_selected_issuer(
    config: dict, keys: dict[str, rsa.RSAPrivateKey]
) -> None:
    verifier = FederatedTokens(**config)
    pins = {"one": keys[SECOND].public_key()}
    with pytest.raises(ValueError):
        verifier.replace_keys(pins)
    assert verifier.verify(sign(keys[FIRST]), PEER).subject == "alice-a"
    config["issuers"][FIRST].replace_keys(pins)
    with pytest.raises(ValueError):
        verifier.verify(sign(keys[FIRST]), PEER)
    assert verifier.verify(sign(keys[SECOND]), PEER).subject == "alice-a"
    assert verifier.verify(sign(keys[SECOND], iss=SECOND), PEER).subject == "alice-b"
