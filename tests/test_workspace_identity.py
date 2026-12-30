"""Synthetic provider with signed claims and no external I/O."""

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

import pytest

from tests.test_studio_oidc import _CONFIG, _ORIGIN, _token
from tools._studio_oidc import OIDC
from tools._workspace_identity import Identity

_SETTINGS = dict(
    _CONFIG,
    issuer="https://127.0.0.1:8443/issuer",
    authorization_endpoint="https://127.0.0.1:8443/login",
    token_endpoint="https://127.0.0.1:8443/token",
    client_id="workspace",
    subject="first",
)
_ACCOUNTS = {
    "red.alice": _SETTINGS,
    "blue.alice": dict(_SETTINGS, subject="second"),
    "red.robin": dict(_SETTINGS, subject="third"),
}
_BEGIN = dict(account="red.alice", binding="a" * 64)


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"green.alice": _SETTINGS},
        {"red.admin": _SETTINGS},
        {"red.alice": dict(_SETTINGS, role="author")},
        {"red.alice": dict(_SETTINGS, issuer="https://remote.invalid")},
        {"red.alice": dict(_SETTINGS, token_endpoint="http://127.0.0.1/token")},
        {"red.alice": dict(_SETTINGS, authorization_endpoint="https://localhost")},
        {**_ACCOUNTS, "red.bob": _SETTINGS},
        {
            **_ACCOUNTS,
            "red.bob": dict(
                _SETTINGS, subject="fourth", issuer="https://127.0.0.1/other"
            ),
        },
    ],
)
def test_reject_invalid_assignments(config: dict[str, dict[str, str]]) -> None:
    with pytest.raises(ValueError):
        Identity(config)


def _start(
    identity: Identity, account: str = "red.alice", **claims: object
) -> tuple[dict[str, str], str]:
    body = dict(_BEGIN, account=account)
    result = identity.begin(_ORIGIN, body)
    assert result.keys() == {"url"}
    assert result["url"].startswith(_SETTINGS["authorization_endpoint"] + "?")
    request = dict(parse_qsl(urlsplit(result["url"]).query))
    defaults = dict(
        iss=_SETTINGS["issuer"], aud="workspace", sub=_ACCOUNTS[account]["subject"]
    )
    token = _token(request, **{**defaults, **claims})
    return dict(body, state=request["state"], code="code"), token


def _login(identity: Identity, account: str = "red.alice") -> str:
    body, token = _start(identity, account)
    with patch.object(OIDC, "_exchange", return_value=token):
        result = identity.finish(_ORIGIN, body)
    assert result.keys() == {"key"}
    return result["key"]


def test_strict_requests_and_unknown_account() -> None:
    identity = Identity(_ACCOUNTS)
    with pytest.raises(ValueError):
        identity.begin(_ORIGIN, dict(_BEGIN, tenant="blue"))
    with pytest.raises(PermissionError):
        identity.begin(_ORIGIN, dict(_BEGIN, account="blue.robin"))
    body, token = _start(identity)
    with patch.object(OIDC, "_exchange", return_value=token) as exchange:
        with pytest.raises(ValueError):
            identity.finish(_ORIGIN, dict(body, role="reviewer"))
        with pytest.raises(ValueError):
            identity.finish(_ORIGIN, _BEGIN)
        with pytest.raises(PermissionError):
            identity.finish(_ORIGIN, dict(body, account="red.robin"))
        with pytest.raises(PermissionError):
            identity.finish(_ORIGIN, dict(body, binding="b" * 64))
        exchange.assert_not_called()


@pytest.mark.parametrize(
    "claims", [{"sub": "second"}, {"sub": "third"}, {"amr": ["pwd"]}, {"aud": "studio"}]
)
def test_invalid_claims_consume_state(claims: dict[str, object]) -> None:
    identity = Identity(_ACCOUNTS)
    body, token = _start(identity, "red.alice", **claims)
    with patch.object(OIDC, "_exchange", return_value=token) as exchange:
        for _ in range(2):
            with pytest.raises(PermissionError):
                identity.finish(_ORIGIN, body)
        exchange.assert_called_once()


def test_concurrent_callbacks_issue_one_session() -> None:
    identity = Identity(_ACCOUNTS)
    body, token = _start(identity, "red.robin")

    def finish(_: int) -> str | None:
        try:
            return identity.finish(_ORIGIN, body)["key"]
        except PermissionError:
            return None

    with patch.object(OIDC, "_exchange", return_value=token) as exchange:
        with ThreadPoolExecutor(4) as pool:
            keys = [key for key in pool.map(finish, range(8)) if key]
        exchange.assert_called_once()
    assert len(keys) == 1
    assert identity.resolve(keys[0]) == "red.robin"


def test_independent_sessions_revoke_and_expire_without_refresh() -> None:
    identity = Identity(_ACCOUNTS)
    with patch("tools._workspace_identity.monotonic", return_value=0) as clock:
        red = _login(identity)
        another = _login(identity)
        blue = _login(identity, "blue.alice")
        assert len({red, another, blue}) == 3
        identity.logout(red)
        with pytest.raises(PermissionError):
            identity.resolve(red)
        clock.return_value = 899
        assert identity.resolve(another) == "red.alice"
        assert identity.resolve(blue) == "blue.alice"
        clock.return_value = 900
        with pytest.raises(PermissionError):
            identity.resolve(another)


def test_capacity_recovers_after_expiry() -> None:
    identity = Identity({"red.alice": _SETTINGS})
    with patch("tools._workspace_identity._MAX_SESSIONS", 1), patch(
        "tools._workspace_identity.monotonic", return_value=0
    ) as clock:
        key = _login(identity)
        with pytest.raises(PermissionError):
            _login(identity)
        assert identity.resolve(key) == "red.alice"
        clock.return_value = 900
        assert identity.resolve(_login(identity)) == "red.alice"


def test_assignment_is_fixed_before_exchange() -> None:
    identity = Identity(_ACCOUNTS)
    body, token = _start(identity)

    def exchange(*args: str) -> str:
        body["account"] = "red.robin"
        return token

    with patch.object(OIDC, "_exchange", side_effect=exchange):
        key = identity.finish(_ORIGIN, body)["key"]
    assert identity.resolve(key) == "red.alice"
