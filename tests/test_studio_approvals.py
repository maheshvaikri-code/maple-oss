"""Shared directory policy with in-process transactions."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest

from tools._studio_directory import Conflict, Directory


class Shared(Directory):
    shared = True


@pytest.fixture
def directory(tmp_path: Path) -> tuple[Shared, dict] | None:
    path = tmp_path / "accounts"
    if os.name != "posix":
        with pytest.raises(ValueError, match="requires POSIX permissions"):
            Shared(path, "lab", create=True)
        assert not list(tmp_path.iterdir())
        return None
    tmp_path.chmod(0o700)
    d = Shared(path, "lab", create=True)
    org = d.change("admin:alice", 0, dict(op="organization", name="A", workspace="A"))
    user = d.change(
        "admin:alice", 1, dict(op="user", org=org, username="synthetic", active=True)
    )
    role = d.change(
        "admin:alice", 2, dict(op="role", org=org, name="writers", access="author")
    )
    return d, dict(op="assign", id=user, role=role, operator="writer")


def test_approval(directory: tuple[Shared, dict] | None) -> None:
    if directory is None:
        return
    d, cmd = directory
    for actor in ["admin", "scim", "admin:", "operator"]:
        with pytest.raises(ValueError):
            d.change(actor, 3, cmd)
    ticket = d.change("admin:alice", 3, cmd)
    assert d.snapshot()["approvals"][0]["command"] == cmd
    assert not d.snapshot()["users"][0]["role"]
    approve = dict(op="approve", id=ticket)
    for actor in ["admin:alice", "admin:ALICE", "scim"]:
        with pytest.raises(ValueError):
            d.change(actor, 3, approve)

    def decide(actor: str) -> str | None:
        try:
            return d.change(actor, 3, approve)
        except Conflict:
            return None

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(decide, ["admin:bob", "admin:carol"])) == {None, cmd["id"]}
    assert not d.snapshot()["approvals"]
    sid = d.open_session(cmd["id"], "A", "writer", "author")
    ticket = d.change(
        "admin:alice", 4, dict(op="access", id=cmd["role"], access="read")
    )
    assert d.check(sid, touch=False) == "author"
    d.change("admin:bob", 4, dict(op="approve", id=ticket))
    with pytest.raises(ValueError):
        d.check(sid, touch=False)
    assert d.snapshot()["audit"][0]["actor"] == "admin:bob"


def test_reject_expire_and_stale(directory: tuple[Shared, dict] | None) -> None:
    if directory is None:
        return
    d, cmd = directory
    ticket = d.change("admin:alice", 3, cmd)
    d.change("admin:bob", 3, dict(op="reject", id=ticket))
    with pytest.raises(Conflict):
        d.change("admin:bob", 3, dict(op="approve", id=ticket))
    with patch("tools._studio_directory.time.time", return_value=100):
        ticket = d.change("admin:alice", 3, cmd)
    with patch("tools._studio_directory.time.time", return_value=1000), pytest.raises(
        Conflict
    ):
        d.change("admin:bob", 3, dict(op="approve", id=ticket))
    ticket = d.change("admin:alice", 3, cmd)
    d.change("scim", 3, dict(op="active", id=cmd["id"], active=False))
    with pytest.raises(Conflict):
        d.change("admin:bob", 4, dict(op="approve", id=ticket))
    assert not d.snapshot()["approvals"]


def test_retention(directory: tuple[Shared, dict] | None) -> None:
    if directory is None:
        return
    d, cmd = directory
    ticket = d.change("admin:alice", 3, cmd)
    d.change("admin:bob", 3, dict(op="approve", id=ticket))
    d.open_session(cmd["id"], "A", "writer", "author")
    team = d.change(
        "admin:alice",
        4,
        dict(
            op="team",
            name="old",
            org=d.snapshot()["users"][0]["org"],
            members=[cmd["id"]],
        ),
    )
    d.change("scim", 5, dict(op="retire", id=cmd["id"]))
    d.change("scim", 6, dict(op="retire", id=team))
    assert d.prune(30) == (0, 0, 0)
    with patch("tools._studio_directory.time.time", return_value=4000000000):
        assert d.prune(30) == (1, 1, 1)
        assert d.prune(30) == (0, 0, 0)
    assert not d.snapshot()["users"] and not d.snapshot()["teams"]
    assert d.snapshot()["audit"][0]["action"] == "prune"
