"""Synthetic identities against the private disposable PostgreSQL cluster."""

import secrets
import traceback
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
from fleet_access import Access

from maple.durable import Database, DurableError
from tests.time_travel_lab import cluster


@pytest.fixture(scope="module")
def db() -> Iterator[Database]:
    with cluster() as database:
        Access(database).install()
        yield database


def login(access: Access, tenant: str, role: str = "runner") -> str:
    return access.exchange(
        secrets.token_hex(16),
        lambda _: ("issuer", "subject"),
        {("issuer", "subject"): (tenant, "sam", role)},
    )


def test_exchange_rejects_untrusted_identity_and_redacts_errors(db: Database) -> None:
    access = Access(db)
    assertion = secrets.token_hex(32)
    grants = {("issuer", "subject"): ("private", "sam", "runner")}

    def fail(value: str) -> tuple[str, str]:
        raise ValueError(value)

    with pytest.raises(PermissionError) as exc:
        access.exchange(assertion, fail, grants)
    assert assertion not in "".join(traceback.format_exception(exc.value))
    for key in [("other", "subject"), ("issuer", "other")]:
        with pytest.raises(PermissionError):
            access.exchange(assertion, lambda _: key, grants)
    for value in ["", "a\0", "x" * 8193]:
        with pytest.raises(PermissionError):
            access.exchange(value, lambda _: ("issuer", "subject"), grants)
    with pytest.raises(PermissionError):
        login(access, "private", "root")
    assert not access.audit("private")


@pytest.mark.parametrize(
    "role,allowed",
    [
        ("runner", {"read", "submit", "branch"}),
        ("reviewer", {"read", "decide"}),
        ("operator", {"read", "revoke", "dispatch"}),
    ],
)
def test_only_explicit_role_actions(db: Database, role: str, allowed: set[str]) -> None:
    access = Access(db)
    token = login(access, role, role)
    for action in ("read", "submit", "branch", "decide", "revoke", "dispatch", token):
        if action in allowed:
            assert access.authenticate(token, action) == (role, "sam", role)
        else:
            with pytest.raises(PermissionError):
                access.authenticate(token, action)
    records = access.audit(role)
    assert {row["outcome"] for row in records} == {"allowed", "denied"}
    assert token not in repr(records)


def test_revocation_across_replicas_is_scoped(db: Database) -> None:
    first, second = Access(db), Access(replace(db))
    one, two, other = (login(first, t) for t in ("red", "red", "blue"))
    second.install()
    second.revoke(one)
    with pytest.raises(PermissionError):
        first.authenticate(one, "read")
    assert second.authenticate(two, "read")[0] == "red"
    first.revoke_actor("red", "sam")
    with pytest.raises(PermissionError):
        second.authenticate(two, "read")
    with pytest.raises(PermissionError):
        login(second, "red")
    assert second.authenticate(other, "read")[0] == "blue"
    assert {r["tenant"] for r in first.audit("blue")} == {"blue"}
    assert "revoke_actor" in {r["action"] for r in second.audit("red")}


def test_server_clock_expiry_and_storage(db: Database) -> None:
    access = Access(db)
    assertion = secrets.token_hex(16)
    token = access.exchange(
        assertion, lambda _: ("i", "s"), {("i", "s"): ("age", "sam", "runner")}
    )
    with db._transaction() as cur:
        cur.execute("SELECT * FROM fleet_access.sessions WHERE tenant='age'")
        stored = repr(cur.fetchall()) + repr(access.audit("age"))
        assert token not in stored and assertion not in stored
        cur.execute(
            "UPDATE fleet_access.sessions SET expires_at=clock_timestamp() "
            "WHERE tenant='age'"
        )
    for value in (token, secrets.token_hex(32), token + " ", ""):
        with pytest.raises(PermissionError):
            access.authenticate(value, "read")
    with pytest.raises(DurableError):
        Access(replace(db, user="travel_reviewer")).audit("age")


def test_shared_request_quota_is_atomic_and_resets(db: Database) -> None:
    replicas = Access(db), Access(replace(db))
    tokens = [login(replica, "busy") for replica in replicas]
    replicas[0].authenticate(tokens[0], "read")
    with db._transaction() as cur:
        cur.execute(
            "UPDATE fleet_access.quotas SET used=599 WHERE tenant='busy' "
            "AND bucket='request'"
        )

    def attempt(index: int) -> bool:
        try:
            replicas[index].authenticate(tokens[index], "read")
        except TimeoutError:
            return False
        return True

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, (0, 1))) == [False, True]
    assert replicas[0].audit("busy")[0]["outcome"] == "limited"
    with db._transaction() as cur:
        cur.execute(
            "UPDATE fleet_access.quotas SET started_at=now()-interval '1 minute' "
            "WHERE tenant='busy'"
        )
    assert attempt(1)


def test_login_quota_is_shared(db: Database) -> None:
    access = Access(db)
    for _ in range(30):
        login(access, "logins")
    with pytest.raises(TimeoutError):
        login(Access(replace(db)), "logins")
