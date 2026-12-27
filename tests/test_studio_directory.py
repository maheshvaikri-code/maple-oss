"""Directory state and authorization across independent Studio processes."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from tools._studio_directory import Conflict, Directory

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Private POSIX directory")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    tmp_path.chmod(0o700)
    return tmp_path / "directory.db"


def change(directory: Directory, op: str, **fields: object) -> str:
    return directory.change(
        "admin", directory.snapshot()["version"], dict(op=op, **fields)
    )


def seed(path: Path) -> tuple[Directory, str, str, str]:
    directory = Directory(path, "acme", create=True)
    org = change(directory, "organization", name="Supply", workspace="procurement")
    user = change(directory, "user", org=org, username="Pat", active=True)
    role = change(directory, "role", org=org, name="Writer", access="author")
    change(directory, "assign", id=user, operator="pg_login", role=role)
    return directory, org, user, role


def test_private_storage(path: Path) -> None:
    with pytest.raises(ValueError):
        Directory(path, "acme")
    assert not path.exists()
    path.parent.chmod(0o750)
    with pytest.raises(ValueError):
        Directory(path, "acme", create=True)
    path.parent.chmod(0o700)
    directory, _, user, _ = seed(path)
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(ValueError):
        Directory(path, "acme", create=True)
    with pytest.raises(ValueError):
        Directory(path, "other")
    link = path.with_suffix(".link")
    link.symlink_to(path)
    with pytest.raises(ValueError):
        Directory(link, "acme")
    session = directory.open_session(user, "procurement", "pg_login", "author")
    path.chmod(0o644)
    with pytest.raises(ValueError):
        directory.check(session)
    path.rename(path.with_suffix(".backup"))
    with pytest.raises(ValueError):
        directory.snapshot()
    assert not path.exists()


def test_concurrent_version(path: Path) -> None:
    directory, org, _, _ = seed(path)
    version = directory.snapshot()["version"]
    barrier = Barrier(2)

    def rename(name: str) -> bool:
        other = Directory(path, "acme")
        barrier.wait(timeout=5)
        try:
            other.change("admin", version, dict(op="rename", id=org, name=name))
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(2) as threads:
        assert sum(threads.map(rename, ["One", "Two"])) == 1
    snapshot = directory.snapshot()
    assert snapshot["version"] == version + 1
    assert len(snapshot["audit"]) == version + 1


def test_scope_and_rollback(path: Path) -> None:
    directory, org, user, role = seed(path)
    other = change(directory, "organization", name="Finance", workspace="finance")
    outsider = change(directory, "user", org=other, username="Pat", active=True)
    team = change(directory, "team", org=org, name="Straße", members=[user])
    before = directory.snapshot()
    invalid: list[dict] = [
        dict(op="members", id=team, members=[user, outsider]),
        dict(op="members", id=team, members=[user, user]),
        dict(op="assign", id=outsider, operator="pg_login", role=role),
        dict(op="assign", id=user, operator="", role=role),
        dict(op="active", id=user, active=1),
        dict(op="active", id=user, active=False, extra="password"),
        dict(op="role", org=org, name="Root", access="admin"),
        dict(op="user", org=org, username="bad name", active=True),
        dict(op="rename", id=org, name="\n"),
    ]
    for command in invalid:
        with pytest.raises(ValueError):
            directory.change("admin", before["version"], command)
    with pytest.raises(ValueError):
        directory.change(
            "scim", before["version"], dict(op="assign", id=user, operator="", role="")
        )
    with pytest.raises(Conflict):
        change(directory, "user", org=org, username="pAt", active=True)
    with pytest.raises(Conflict):
        change(directory, "team", org=org, name="STRASSE", members=[])
    with pytest.raises(Conflict):
        change(directory, "organization", name="Another", workspace="procurement")
    assert directory.snapshot() == before
    for args in [
        (user, "finance", "pg_login", "author"),
        (user, "procurement", "pg_login", "reviewer"),
        (user, "procurement", "wrong", "author"),
        (outsider, "finance", "pg_login", "author"),
    ]:
        with pytest.raises(ValueError):
            directory.open_session(*args)
    change(directory, "retire", id=user)
    assert directory.snapshot()["teams"][0]["members"] == []
    with pytest.raises(ValueError):
        change(directory, "members", id=team, members=[user])
    change(directory, "retire", id=team)
    with pytest.raises(ValueError):
        change(directory, "members", id=team, members=[])


def test_revocation_restart_and_redaction(path: Path) -> None:
    directory, _, user, role = seed(path)
    other = Directory(path, "acme")
    assert directory.snapshot() == other.snapshot()

    def login() -> str:
        return directory.open_session(user, "procurement", "pg_login", "author")

    session = login()
    assert other.check(session) == "author"
    change(other, "active", id=user, active=False)
    with pytest.raises(ValueError):
        login()
    change(other, "active", id=user, active=True)
    with pytest.raises(ValueError):
        directory.check(session)
    session = login()
    change(other, "access", id=role, access="read")
    with pytest.raises(ValueError):
        directory.check(session)
    session = login()
    assert directory.check(session) == "read"
    change(other, "revoke", id=session)
    with pytest.raises(ValueError):
        directory.check(session)
    session = login()
    change(other, "assign", id=user, operator="", role="")
    with pytest.raises(ValueError):
        directory.check(session)
    with pytest.raises(ValueError):
        login()
    change(other, "assign", id=user, operator="pg_login", role=role)
    session = login()
    change(other, "retire", id=user)
    with pytest.raises(ValueError):
        directory.check(session)
    with pytest.raises(ValueError):
        change(other, "active", id=user, active=True)
    assert directory.snapshot()["sessions"] == []
    other.event("operator", "denied", user)
    for args in [
        ("unknown", "denied", user),
        ("operator", "password", user),
        ("operator", "denied", "Pat"),
    ]:
        with pytest.raises(ValueError):
            other.event(*args)
    audit = directory.snapshot()["audit"]
    assert audit[0]["target"] == user and audit[0]["action"] == "denied"
    assert all(
        field not in str(audit) for field in ["Pat", "Writer", "Supply", "pg_login"]
    )


def test_deadlines(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    directory, _, user, _ = seed(path)
    now = 10000
    monkeypatch.setattr("tools._studio_directory.time.time", lambda: now)
    session = directory.open_session(user, "procurement", "pg_login", "author")
    idle = directory.open_session(user, "procurement", "pg_login", "author")
    for _ in range(31):
        now += 899
        assert directory.check(session, touch=True) == "author"
    with pytest.raises(ValueError):
        directory.check(idle)
    now = 10000 + 8 * 3600
    with pytest.raises(ValueError):
        directory.check(session, touch=True)
    assert directory.snapshot()["sessions"] == []
    session = directory.open_session(user, "procurement", "pg_login", "author")
    directory.close_session(session)
    directory.close_session(session)
    with pytest.raises(ValueError):
        directory.check(session)


def test_admin_history_and_idle_boundary(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _, user, _ = seed(path)
    version = directory.snapshot()["version"]
    for action in ("login", "logout", "denied"):
        directory.event("admin", action, "admin")
    assert [event["action"] for event in directory.snapshot()["audit"][:3]] == [
        "denied",
        "logout",
        "login",
    ]
    now = 10000
    monkeypatch.setattr("tools._studio_directory.time.time", lambda: now)
    session = directory.open_session(user, "procurement", "pg_login", "author")
    now += 899
    assert directory.check(session) == "author"
    now += 1
    with pytest.raises(ValueError):
        directory.check(session, touch=True)
    assert directory.snapshot()["version"] == version


def test_reviewers_and_membership(path: Path) -> None:
    directory, org, user, role = seed(path)
    team = change(directory, "team", org=org, name="Reviewers", members=[user])
    change(directory, "access", id=role, access="reviewer")
    with pytest.raises(ValueError):
        directory.open_session(user, "procurement", "pg_login", "author")
    session = directory.open_session(user, "procurement", "pg_login", "reviewer")
    change(directory, "members", id=team, members=[])
    assert directory.check(session) == "reviewer"
    change(directory, "assign", id=user, operator="other", role=role)
    with pytest.raises(ValueError):
        directory.check(session)


def test_security_history_records_effect(path: Path) -> None:
    directory, _, user, role = seed(path)
    change(directory, "active", id=user, active=False)
    change(directory, "active", id=user, active=True)
    change(directory, "access", id=role, access="read")
    change(directory, "assign", id=user, role="", operator="")
    assert [e["action"] for e in directory.snapshot()["audit"][:4]] == [
        "unassign",
        "access_read",
        "reactivate",
        "suspend",
    ]
