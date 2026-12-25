"""Offline checks for host-owned credential lifetimes and isolation."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import Any

import pytest

from maple.connect import credentials
from maple.connect.contract import ConnectError
from maple.connect.credentials import CredentialStore, OAuthToken


@pytest.mark.parametrize("bad", ["", " ", "a\n", "\ud800", "a" * 16385, None, 0])
def test_invalid_secret_preserves_binding(bad: Any) -> None:
    store = CredentialStore()
    store.rotate("east", "crm", "initial")
    with pytest.raises(ConnectError, match="^invalid$"):
        store.rotate("east", "crm", bad)
    with pytest.raises(ConnectError, match="^invalid$"):
        OAuthToken("access", bad, 100)
    assert store("east", "crm") == "initial"


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf"), "0", 10**500])
def test_invalid_seconds(bad: Any) -> None:
    with pytest.raises(ConnectError, match="^invalid$"):
        CredentialStore(skew=bad)
    with pytest.raises(ConnectError, match="^invalid$"):
        OAuthToken("access", "refresh", bad)


def test_static_isolation_and_idempotent_removal() -> None:
    store = CredentialStore()
    store.rotate("east", "crm", "one")
    store.rotate("west", "crm", "two")
    store.rotate("east", "mail", "three")
    with pytest.raises(ConnectError, match="^invalid$"):
        store.rotate("east", "../crm", "four")
    with pytest.raises(ConnectError, match="^invalid$"):
        store.revoke("east\n", "crm")
    store.revoke("east", "crm")
    store.revoke("east", "crm")
    with pytest.raises(ConnectError, match="^failed$"):
        store("east", "crm")
    assert store.status("east", "crm")["kind"] == "missing"
    assert store.status("west", "crm")["kind"] == "static"
    assert store("west", "crm") == "two"
    assert store("east", "mail") == "three"


def test_capacity_allows_replacement() -> None:
    store = CredentialStore()
    for i in range(1024):
        store.rotate("east", str(i), "x")
    with pytest.raises(ConnectError, match="^failed$"):
        store.rotate("east", "other", "x")
    store.rotate("east", "0", "y")
    assert store("east", "0") == "y"


def test_skew_boundary_rotates_both_tokens_without_disclosure() -> None:
    now = 69
    store = CredentialStore(clock=lambda: now)
    calls = []

    def refresh(tenant: str, alias: str, value: str) -> OAuthToken:
        calls.append((tenant, alias, value))
        return OAuthToken("next", "replacement", now + 100)

    token = OAuthToken("private", "renew", 100)
    store.oauth("east", "crm", token, refresh)
    assert store.status("east", "crm") == {
        "kind": "oauth",
        "expires_at": 100,
        "refreshing": False,
    }
    assert "private" not in repr(token) and "renew" not in repr(token)
    assert store("east", "crm") == "private"
    assert not calls
    now = 70
    assert store("east", "crm") == "next"
    now = 170
    assert store("east", "crm") == "next"
    assert calls == [("east", "crm", "renew"), ("east", "crm", "replacement")]


@pytest.mark.parametrize("failure", ["exception", "malformed", "expired", "near"])
def test_refresh_errors_do_not_leak_or_fall_back(failure: str) -> None:
    store = CredentialStore(clock=lambda: 90)

    def refresh(*args: str) -> Any:
        if failure == "exception":
            raise ValueError("private")
        if failure == "malformed":
            return "private"
        return OAuthToken("other", "replacement", 90 if failure == "expired" else 120)

    store.oauth("east", "crm", OAuthToken("private", "renew", 100), refresh)
    with pytest.raises(ConnectError, match="^failed$") as error:
        store("east", "crm")
    assert error.value.__context__ is None
    assert store.status("east", "crm")["refreshing"] is False


@pytest.mark.parametrize(
    "action", ["success", "failure", "rotate", "revoke", "timeout"]
)
def test_concurrent_resolution(action: str, monkeypatch: pytest.MonkeyPatch) -> None:
    started, release, waiting = Event(), Event(), Event()
    calls = []

    class SignalWait(Event):
        def wait(self, timeout: Any = None) -> bool:
            waiting.set()
            assert timeout == 5
            return super().wait(0 if action == "timeout" else timeout)

    monkeypatch.setattr(credentials, "Event", SignalWait)
    store = CredentialStore(clock=lambda: 100)

    def refresh(*args: str) -> OAuthToken:
        calls.append(args)
        started.set()
        assert release.wait(5)
        if action == "failure":
            raise ValueError("private")
        return OAuthToken("renewed", "replacement", 200)

    store.oauth("east", "crm", OAuthToken("expired", "renew", 99), refresh)
    with ThreadPoolExecutor(2) as pool:
        leader = pool.submit(store, "east", "crm")
        try:
            assert started.wait(5)
            assert store.status("east", "crm")["refreshing"]
            follower = pool.submit(store, "east", "crm")
            assert waiting.wait(5)
            store.rotate("west", "crm", "independent")
            assert store("west", "crm") == "independent"
            if action == "rotate":
                store.rotate("east", "crm", "manual")
            elif action == "revoke":
                store.revoke("east", "crm")
            elif action == "timeout":
                with pytest.raises(ConnectError, match="^failed$"):
                    follower.result(2)
        finally:
            release.set()
        for task in (leader, follower):
            if action == "success" or (action == "timeout" and task is leader):
                assert task.result(5) == "renewed"
            else:
                with pytest.raises(ConnectError, match="^failed$"):
                    task.result(5)
    assert calls == [("east", "crm", "renew")]
    if action == "rotate":
        assert store("east", "crm") == "manual"
    elif action == "revoke":
        assert store.status("east", "crm")["kind"] == "missing"


@pytest.mark.parametrize("malformed", [True, False])
def test_uncertain_exchange_requires_host_reinstall(malformed: bool) -> None:
    store = CredentialStore(clock=lambda: 10)
    calls = []

    def refresh(*args: str) -> Any:
        calls.append(args)
        if malformed:
            return None
        raise ValueError("private")

    store.oauth("east", "crm", OAuthToken("first", "spent", 10), refresh)
    for _ in range(2):
        with pytest.raises(ConnectError, match="^failed$"):
            store("east", "crm")
    assert calls == [("east", "crm", "spent")]
    assert store.status("east", "crm")["kind"] == "missing"


def test_short_replacement_never_replays_spent_refresh_token() -> None:
    calls = []
    store = CredentialStore(clock=lambda: 100)

    def refresh(tenant: str, alias: str, value: str) -> OAuthToken:
        calls.append(value)
        return OAuthToken("new", "replacement", 110 if len(calls) == 1 else 200)

    store.oauth("east", "crm", OAuthToken("first", "spent", 100), refresh)
    with pytest.raises(ConnectError, match="^failed$"):
        store("east", "crm")
    assert calls == ["spent"]
    assert store("east", "crm") == "new"
    assert calls == ["spent", "replacement"]


def test_clock_failure_redacted_without_exchange() -> None:
    def clock() -> float:
        raise ValueError("private")

    store = CredentialStore(clock=clock)
    store.oauth(
        "east", "crm", OAuthToken("first", "renew", 101), lambda *args: pytest.fail()
    )
    with pytest.raises(ConnectError, match="^failed$") as error:
        store("east", "crm")
    assert error.value.__context__ is None
    assert store.status("east", "crm")["kind"] == "oauth"
