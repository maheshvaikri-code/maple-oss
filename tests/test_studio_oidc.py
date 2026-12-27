"""Offline Studio OIDC tests with a real RSA signature and fake HTTPS transport."""

from __future__ import annotations

import hashlib
import json
import time
from base64 import urlsafe_b64encode
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tools._studio_oidc import OIDC

_ORIGIN = "http://127.0.0.1:4242"
_BINDING = "a" * 64
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_CONFIG = dict(
    issuer="https://id.example/tenant",
    authorization_endpoint="https://id.example/login",
    token_endpoint="https://id.example/token",
    client_id="studio",
    subject="operator",
    public_key=_KEY.public_key()
    .public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    .decode(),
    kid="primary",
)


@pytest.mark.parametrize(
    "changes",
    [
        {"extra": "x"},
        {"client_id": ""},
        {"subject": " "},
        {"kid": None},
        {"public_key": "invalid"},
        {"issuer": "http://id.example"},
        {"authorization_endpoint": "https://id.example/?state=bad"},
        {"token_endpoint": "https://user@id.example"},
        {"token_endpoint": "https://id.example:65536"},
        {"token_endpoint": "https://id.example\\@evil.example"},
        {"token_endpoint": "https://id.example\n"},
        {"issuer": "https://id.example#bad"},
    ],
)
def test_invalid_configuration(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        OIDC({**_CONFIG, **changes})


@pytest.mark.parametrize(
    "origin,binding",
    [
        ("https://id.example", _BINDING),
        (_ORIGIN + "/path", _BINDING),
        (_ORIGIN, "a" * 63),
        (_ORIGIN, "A" * 64),
        (_ORIGIN, "g" * 64),
    ],
)
def test_invalid_start(origin: str, binding: str) -> None:
    with pytest.raises(ValueError):
        OIDC(_CONFIG).begin(origin, binding)


def _start(client: OIDC) -> dict[str, str]:
    url = client.begin(_ORIGIN, _BINDING)
    assert url.startswith(_CONFIG["authorization_endpoint"] + "?")
    return dict(parse_qsl(urlsplit(url).query))


def _token(req: dict[str, str], **changes: object) -> str:
    now = int(time.time())
    claims: dict[str, object] = dict(
        iss=_CONFIG["issuer"],
        sub="operator",
        aud="studio",
        iat=now,
        exp=now + 60,
        nonce=req["nonce"],
        amr=["pwd", "mfa"],
    )
    claims.update(changes)
    return jwt.encode(claims, _KEY, algorithm="RS256", headers={"kid": "primary"})


def _finish(client: OIDC, req: dict[str, str]) -> bool:
    return client.finish(_ORIGIN, _BINDING, "code", req["state"])


@pytest.mark.parametrize(
    "changes",
    [
        {"iss": "https://id.example/ten"},
        {"sub": "other"},
        {"aud": "other"},
        {"aud": ["studio", "other"]},
        {"azp": "other"},
        {"azp": None},
        {"iat": None},
        {"iat": True},
        {"iat": 2**40},
        {"exp": 1},
        {"exp": "9999999999"},
        {"nonce": "stale"},
        {"amr": ["pwd"]},
        {"amr": "mfa"},
        {"amr": [1, "mfa"]},
    ],
)
def test_invalid_signed_claims(changes: dict[str, object]) -> None:
    client = OIDC(_CONFIG)
    req = _start(client)
    with patch.object(client, "_exchange", return_value=_token(req, **changes)):
        assert not _finish(client, req)


def test_signature_and_key_pinning() -> None:
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    for key, kid, algorithm in [
        (other, "primary", "RS256"),
        (_KEY, "other", "RS256"),
        (_KEY, "primary", "RS512"),
    ]:
        client = OIDC(_CONFIG)
        req = _start(client)
        claims = jwt.decode(
            _token(req), _KEY.public_key(), algorithms=["RS256"], audience="studio"
        )
        token = jwt.encode(claims, key, algorithm=algorithm, headers={"kid": kid})
        with patch.object(client, "_exchange", return_value=token):
            assert not _finish(client, req)


def test_state_bound_to_origin_tab_and_expiry() -> None:
    client = OIDC(_CONFIG)
    with patch.object(client, "_exchange") as exchange, patch(
        "tools._studio_oidc.monotonic", return_value=0
    ) as clock:
        req = _start(client)
        assert not client.finish(_ORIGIN, _BINDING, "code", "unknown")
        assert not client.finish(_ORIGIN + "1", _BINDING, "code", req["state"])
        assert not client.finish(_ORIGIN, "b" * 64, "code", _start(client)["state"])
        assert not client.finish(_ORIGIN, _BINDING, "x" * 4097, _start(client)["state"])
        first = _start(client)
        for _ in range(32):
            req = _start(client)
        assert not _finish(client, first)
        clock.return_value = 300
        assert not _finish(client, req)
        exchange.assert_not_called()


def test_single_use_pkce_exchange() -> None:
    client = OIDC(_CONFIG)
    req = _start(client)
    callback = _ORIGIN + "/auth/callback"
    assert req["redirect_uri"] == callback
    assert req["response_type"] == "code"
    assert req["scope"] == "openid"
    assert req["client_id"] == "studio"
    assert req["code_challenge_method"] == "S256"
    assert req["nonce"] != req["state"]
    with patch("tools._studio_oidc.HTTPSConnection") as https:
        conn = https.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(
            {"id_token": _token(req, aud=["studio", "other"], azp="studio")}
        ).encode()
        with ThreadPoolExecutor(4) as pool:
            assert sum(pool.map(lambda _: _finish(client, req), range(8))) == 1
        https.assert_called_once_with("id.example", None, timeout=5)
        conn.request.assert_called_once()
        method, path, body, headers = conn.request.call_args.args
        assert (method, path) == ("POST", "/token")
        assert headers["Content-Type"] == "application/x-www-form-urlencoded"
        form = dict(parse_qsl(body))
        verifier = form.pop("code_verifier")
        assert form == dict(
            client_id="studio",
            code="code",
            grant_type="authorization_code",
            redirect_uri=callback,
        )
        challenge = (
            urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        assert req["code_challenge"] == challenge
        response.read.assert_called_once_with(65537)
        conn.close.assert_called_once()


@pytest.mark.parametrize(
    "status,body",
    [
        (302, b""),
        (500, b""),
        (200, b"{}"),
        (200, b"not JSON"),
        (200, b" " * 65537),
        (200, b'{"id_token":123}'),
        (200, b'{"id_token":"invalid"}'),
        (200, None),
    ],
)
def test_failed_exchange_is_never_retried(status: int, body: bytes | None) -> None:
    client = OIDC(_CONFIG)
    req = _start(client)
    with patch("tools._studio_oidc.HTTPSConnection") as https:
        conn = https.return_value
        response = conn.getresponse.return_value
        response.status = status
        response.read.return_value = body
        if body is None:
            response.read.side_effect = TimeoutError
        assert not _finish(client, req)
        assert not _finish(client, req)
        conn.request.assert_called_once()
        conn.close.assert_called_once()


def test_expiry_checked_after_exchange() -> None:
    client = OIDC(_CONFIG)
    with patch("tools._studio_oidc.monotonic", side_effect=[0, 299, 300]):
        req = _start(client)
        with patch.object(client, "_exchange", return_value=_token(req)) as exchange:
            assert not _finish(client, req)
            exchange.assert_called_once()


def test_provider_error_cannot_include_success_token() -> None:
    client = OIDC(_CONFIG)
    req = _start(client)
    with patch("tools._studio_oidc.HTTPSConnection") as https:
        response = https.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(
            {"error": "denied", "id_token": _token(req)}
        ).encode()
        assert not _finish(client, req)
