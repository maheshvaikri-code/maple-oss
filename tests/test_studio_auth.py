"""Exercise Studio local authentication and session boundaries without a server."""

from __future__ import annotations

import base64
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP

from tools._studio_auth import Attempts, LocalCredentials, Sessions, create_local

_SECRET = bytes(range(20))
_PASSWORD = "synthetic passphrase"
_USER = "author"


def _code(now: int) -> str:
    return TOTP(_SECRET, 6, hashes.SHA1(), 30).generate(now).decode()


@pytest.fixture(scope="module")
def config() -> dict[str, str]:
    return create_local(_USER, _PASSWORD, _SECRET)


def test_enrollment_validation() -> None:
    for name in ("", " user", "a" * 129, "a\n"):
        with pytest.raises(ValueError):
            create_local(name, _PASSWORD, _SECRET)
    for password in ("x" * 11, " " * 12, "x" * 257, _PASSWORD + "\x00"):
        with pytest.raises(ValueError):
            create_local(_USER, password, _SECRET)
    with pytest.raises(ValueError):
        create_local(_USER, _PASSWORD, _SECRET[:-1])


def test_config_validation(config: dict[str, str]) -> None:
    assert config["secret"] == base64.b32encode(_SECRET).decode()
    assert _PASSWORD not in json.dumps(config)
    assert create_local(_USER, _PASSWORD, _SECRET)["digest"] != config["digest"]
    for bad in (
        {},
        {**config, "extra": "value"},
        {**config, "username": ""},
        {**config, "digest": "a" * 63},
        {**config, "salt": "g" * 32},
        {**config, "secret": "A" * 31 + "0"},
        {**config, "salt": None},
    ):
        with pytest.raises(ValueError):
            LocalCredentials(bad)


def test_factors_and_clock_rollback(config: dict[str, str]) -> None:
    credentials = LocalCredentials(json.loads(json.dumps(config)))
    with patch("tools._studio_auth.time.time", return_value=89) as clock:
        code = _code(89)
        for malformed in (None, 123456, "１２３４５６", code + "\n", code[:-1]):
            assert not credentials.verify(_USER, _PASSWORD, malformed)
        assert not credentials.verify("reviewer", _PASSWORD, code)
        assert not credentials.verify(_USER, _PASSWORD + "x", code)
        assert not credentials.verify(_USER, _PASSWORD, _code(90))
        assert credentials.verify(_USER, _PASSWORD, code)
        clock.return_value = 90
        assert not credentials.verify(_USER, _PASSWORD, code)
        assert credentials.verify(_USER, _PASSWORD, _code(90))
        clock.return_value = 89
        assert not credentials.verify(_USER, _PASSWORD, code)


def test_concurrent_code_consumed_once(config: dict[str, str]) -> None:
    credentials = LocalCredentials(config)
    start = Barrier(2)

    def login(_: int) -> bool:
        start.wait(timeout=5)
        return credentials.verify(_USER, _PASSWORD, _code(89))

    with patch("tools._studio_auth.time.time", return_value=89):
        with ThreadPoolExecutor(2) as pool:
            assert sum(pool.map(login, range(2))) == 1


def test_sessions_rotate_and_revoke() -> None:
    sessions = Sessions()
    assert not sessions.valid("", touch=True)
    first = sessions.issue()
    second = sessions.issue()
    sessions.revoke(first)
    assert not sessions.valid(first, touch=True)
    assert not sessions.valid("ß" * len(second), touch=True)
    assert sessions.valid(second, touch=False)
    sessions.revoke(second)
    assert not sessions.valid(second, touch=True)


def test_sessions_idle_and_absolute_expiration() -> None:
    sessions = Sessions()
    with patch("tools._studio_auth.time.monotonic", return_value=0) as clock:
        token = sessions.issue()
        clock.return_value = 899.999
        assert sessions.valid(token, touch=False)
        assert not sessions.valid("wrong", touch=True)
        clock.return_value = 900
        assert not sessions.valid(token, touch=True)
        token = sessions.issue()
        for elapsed in range(600, 28800, 600):
            clock.return_value = 900 + elapsed
            assert sessions.valid(token, touch=True)
        clock.return_value = 900 + 28799.999
        assert sessions.valid(token, touch=True)
        clock.return_value = 900 + 28800
        assert not sessions.valid(token, touch=True)


def test_attempts_sliding_window() -> None:
    attempts = Attempts()
    with patch("tools._studio_auth.time.monotonic", return_value=0) as clock:
        assert attempts.allow()
        clock.return_value = 1
        with ThreadPoolExecutor(10) as pool:
            assert sum(pool.map(lambda _: attempts.allow(), range(10))) == 4
        clock.return_value = 59.999
        assert not attempts.allow()
        clock.return_value = 60
        assert attempts.allow()
        assert not attempts.allow()
        clock.return_value = 61
        assert attempts.allow()
