"""Local project catalog boundary, restart and authorization regressions."""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Event, Thread
from typing import Any, Iterator

import pytest

from tools._studio_directory import Conflict
from tools._studio_projects import Projects

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private POSIX catalog")


def catalog(root: Path, lab: bool = True) -> Projects:
    return Projects(root, lab=lab, org="northstar", name="procurement")


@pytest.fixture
def db(tmp_path: Path) -> Iterator[Projects]:
    store = catalog(tmp_path / "catalog")
    try:
        yield store
    finally:
        store.close()


def command(
    db: Projects, op: str, role: str = "author", **values: Any
) -> dict[str, Any]:
    rev = db.request(role, db.default, {})["revision"]
    return db.request(role, db.default, dict(op=op, revision=rev, **values))


def test_isolated_reversible_sharing(db: Projects) -> None:
    src = db.default
    command(db, "template", scope=src, name="prompt", text="Compare quotes")
    command(db, "secret", scope=src, name="key_alias")
    finance = command(db, "create", org="northstar", name="finance")["projects"][-1]
    dest = finance["environments"]["development"]["id"]
    assert finance["environments"]["development"]["resources"] == []
    command(db, "member", project=finance["id"], reviewer=True)
    grant = dict(scope=src, target=dest, name="prompt")
    shared = command(db, "share", **grant)
    source, target = [p["environments"]["development"] for p in shared["projects"]]
    assert source["resources"][0]["targets"] == [dest]
    assert target["resources"][0]["source"] == src
    assert not target["secrets"]
    reviewer = db.request("reviewer", dest, {})
    assert "key_alias" not in json.dumps(reviewer)
    assert (
        reviewer["projects"][1]["environments"]["development"]["resources"][0]["text"]
        == "Compare quotes"
    )
    assert not reviewer["projects"][1]["environments"]["staging"]["resources"]
    assert "Compare quotes" not in json.dumps(shared["audit"])
    assert not command(db, "unshare", **grant)["projects"][1]["environments"][
        "development"
    ]["resources"]
    other = command(db, "create", org="another", name="finance")["projects"][-1]
    with pytest.raises(PermissionError):
        command(
            db,
            "share",
            scope=src,
            name="prompt",
            target=other["environments"]["development"]["id"],
        )
    command(db, "unsecret", scope=src, name="key_alias")


def test_clone_copies_only_template_and_limit(db: Projects) -> None:
    p = db.request("author", "", {})["projects"][0]
    command(db, "secret", scope=db.default, name="vault")
    command(db, "quota", scope=db.default, limit=64, paused=True)
    command(db, "template", scope=db.default, name="plan", text="Investigate")
    clone = command(db, "clone", project=p["id"], name="copy")["projects"][-1]
    dev = clone["environments"]["development"]
    assert dev["id"] != db.default
    assert not dev["secrets"] and not dev["paused"] and not clone["reviewer"]
    assert dev["limit"] == 64 and dev["resources"][0]["text"] == "Investigate"
    assert clone["environments"]["staging"]["limit"] == 32
    assert len(db.request("reviewer", "", {})["projects"]) == 1
    with pytest.raises(PermissionError):
        command(db, "select", role="reviewer", scope=dev["id"])
    command(db, "member", project=clone["id"], reviewer=True)
    command(db, "select", role="reviewer", scope=dev["id"])
    assert db.request("reviewer", "", {})["last"] == dev["id"]
    command(db, "archive", project=clone["id"])
    assert db.request("reviewer", dev["id"], {})["last"] == db.default
    with pytest.raises(PermissionError), db.guard("author", dev["id"]):
        pytest.fail()
    command(db, "restore", project=clone["id"])
    with db.guard("reviewer", dev["id"]) as context:
        assert context == ("northstar", "copy", "development")


def test_revocation_is_serialized(db: Projects) -> None:
    project = command(db, "create", org="northstar", name="team")["projects"][-1]
    pid = project["id"]
    scope = project["environments"]["staging"]["id"]
    command(db, "member", project=pid, reviewer=True)
    started, done = Event(), Event()

    def revoke() -> None:
        started.set()
        command(db, "member", project=pid, reviewer=False)
        done.set()

    with db.guard("reviewer", scope):
        t = Thread(target=revoke)
        t.start()
        assert started.wait(2)
        assert not done.is_set()
    t.join(3)
    assert done.is_set()
    with pytest.raises(PermissionError), db.guard("reviewer", scope):
        pytest.fail()
    assert db.request("reviewer", scope, {})["active"] == db.default


def test_persistence_requires_explicit_rebinding(tmp_path: Path) -> None:
    root = tmp_path / "private"
    first = catalog(root, False)
    first.bind(first.default)
    first.pin(first.default, ("a" * 64, "b" * 64))
    with pytest.raises(OSError):
        catalog(root, False)
    with pytest.raises(PermissionError):
        command(first, "quota", scope=first.default, limit=1, paused=True)
    uid = first.register("northstar", "billing", "production")
    first.pin(uid, ("c" * 64, "d" * 64))
    command(first, "select", scope=uid)
    command(first, "secret", scope=uid, name="private_alias")
    command(first, "template", scope=uid, name="policy", text="Private")
    first.close()
    with pytest.raises(ValueError):
        catalog(root)
    again = catalog(root, False)
    try:
        with pytest.raises(PermissionError), again.guard("author", uid):
            pytest.fail()
        again.bind(again.default)
        again.pin(again.default, ("a" * 64, "b" * 64))
        assert again.request("author", "", {})["last"] == again.default
        assert uid == again.register("northstar", "billing", "production")
        again.pin(uid, ("c" * 64, "d" * 64))
        state = again.request("author", "", {})
        assert state["last"] == uid
        assert state["projects"][1]["environments"]["production"]["secrets"] == [
            "private_alias"
        ]
        command(again, "archive", project=state["projects"][1]["id"])
    finally:
        again.close()
    third = catalog(root, False)
    try:
        assert uid == third.register("northstar", "billing", "production")
        third.pin(uid, ("c" * 64, "d" * 64))
        with pytest.raises(PermissionError), third.guard("author", uid):
            pytest.fail()
    finally:
        third.close()


def test_stale_role_schema_and_recovery(db: Projects) -> None:
    initial = db.request("author", "", {})
    p = initial["projects"][0]["id"]
    with pytest.raises(Conflict):
        command(db, "archive", project=p)
    with pytest.raises(Conflict):
        command(db, "member", project=p, reviewer=False)
    with pytest.raises(PermissionError):
        command(db, "secret", role="reviewer", scope=db.default, name="alias")
    with pytest.raises(ValueError):
        command(db, "secret", scope=db.default, name="alias", value="forbidden")
    with pytest.raises(ValueError):
        command(db, "quota", scope=db.default, limit=True, paused=False)
    with pytest.raises(ValueError):
        command(db, "create", org="../escape", name="test")
    command(db, "create", org="northstar", name="research")
    with pytest.raises(Conflict):
        db.request(
            "author",
            "",
            dict(op="select", scope=db.default, revision=initial["revision"]),
        )
    assert db.request("author", "", {})["revision"] == initial["revision"] + 1


def test_permissions_and_storage_tamper(tmp_path: Path) -> None:
    root = tmp_path / "private"
    root.mkdir()
    root.chmod(0o755)
    with pytest.raises(OSError):
        catalog(root)
    root.chmod(0o700)
    db = catalog(root)
    try:
        proof = next(root.iterdir())
        proof.chmod(0o644)
        with pytest.raises(OSError):
            db.request("author", "", {})
        proof.chmod(0o600)
        proof.write_bytes(b"{}")
        with pytest.raises(OSError), db.guard("author", db.default):
            pytest.fail()
    finally:
        db.close()
    with pytest.raises(ValueError):
        catalog(root)


def test_meter_change_detected_before_edit(db: Projects) -> None:
    usage = dict(limit=32, used=0, paused=False)

    def meter(limit: int | None, paused: bool | None) -> dict[str, Any]:
        if limit is not None:
            usage.update(limit=limit, paused=bool(paused))
        return usage

    db.meter(db.default, meter)
    original = db.request("author", "", {})
    usage.update(limit=12)
    with pytest.raises(Conflict):
        db.request(
            "author",
            "",
            dict(
                op="quota",
                scope=db.default,
                limit=16,
                paused=True,
                revision=original["revision"],
            ),
        )
    assert usage["limit"] == 12
    command(db, "quota", scope=db.default, limit=25, paused=True)
    assert usage["limit"] == 25


def test_meter_rollback_when_catalog_write_fails(
    db: Projects, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = []

    def meter(limit: int | None, paused: bool | None) -> dict[str, Any]:
        if limit is not None:
            seen.append((limit, paused))
        return dict(limit=32, used=0, paused=False)

    def fail(state: dict[str, Any]) -> None:
        raise OSError("write failed")

    db.meter(db.default, meter)
    monkeypatch.setattr(db._store, "save", fail)
    with pytest.raises(OSError):
        command(db, "quota", scope=db.default, limit=20, paused=True)
    assert seen[-2:] == [(20, True), (32, False)]


def test_bindings_pin_both_databases_across_restarts(tmp_path: Path) -> None:
    aliases = ("a" * 64, "b" * 64)
    root = tmp_path / "bound"
    db = catalog(root, False)
    try:
        db.bind(db.default)
        db.pin(db.default, aliases)
        initial = db.request("author", "", {})
        assert all(alias not in json.dumps(initial) for alias in aliases)
        db.pin(db.default, aliases)
        assert initial == db.request("author", "", {})
    finally:
        db.close()
    other = catalog(root, False)
    try:
        # Neither the first scope nor its databases are in this launch.
        scope = other.register("northstar", "second", "staging")
        for pair in (
            (aliases[0], "c" * 64),
            ("d" * 64, aliases[1]),
            (aliases[1], "e" * 64),
        ):
            with pytest.raises(Conflict):
                other.pin(scope, pair)
        with pytest.raises(ValueError):
            other.pin(scope, ("not-a-fingerprint", "c" * 64))
        with pytest.raises(ValueError):
            other.pin(scope, ("c" * 64, "c" * 64))
        other.pin(scope, ("c" * 64, "d" * 64))
        other.bind(other.default)
        with pytest.raises(Conflict):
            other.pin(other.default, (aliases[1], aliases[0]))
        with pytest.raises(Conflict):
            other.pin(other.default, (aliases[0], "e" * 64))
        other.pin(other.default, aliases)
    finally:
        other.close()


def test_lab_refuses_database_pin(db: Projects) -> None:
    with pytest.raises(ValueError):
        db.pin(db.default, ("a" * 64, "b" * 64))


def test_real_scope_requires_pin_and_explicit_review(tmp_path: Path) -> None:
    db = catalog(tmp_path / "review", False)
    try:
        db.bind(db.default)
        with pytest.raises(PermissionError), db.guard("author", db.default):
            pytest.fail()
        db.pin(db.default, ("a" * 64, "b" * 64))
        assert db.request("reviewer", "", {})["projects"] == []
        pid = db.request("author", "", {})["projects"][0]["id"]
        command(db, "member", project=pid, reviewer=True)
        assert db.request("reviewer", "", {})["active"] == db.default
        other = db.register("northstar", "finance", "staging")
        db.pin(other, ("c" * 64, "d" * 64))
        other_pid = db.request("author", "", {})["projects"][1]["id"]
        command(db, "member", project=other_pid, reviewer=True)
        production = db.register("northstar", "procurement", "production")
        db.pin(production, ("e" * 64, "f" * 64))
        assert db.request("reviewer", db.default, {})["active"] == other
        with pytest.raises(PermissionError), db.guard("reviewer", production):
            pytest.fail()
        command(db, "member", project=pid, reviewer=True)
        with db.guard("reviewer", production) as context:
            assert context == ("northstar", "procurement", "production")
        command(db, "member", project=pid, reviewer=False)
        command(db, "member", project=other_pid, reviewer=False)
        assert not db.request("reviewer", other, {})["active"]
    finally:
        db.close()


def test_late_conflict_does_not_commit_partial_bindings(tmp_path: Path) -> None:
    directory = tmp_path / "catalog"
    db = Projects(directory, lab=False, org="org", name="desk")
    dev = ("org", "desk", "development")
    try:
        db.configure({dev: ("a" * 64, "b" * 64)})
        state = db.request("author", "", {})
        db.request(
            "author",
            "",
            dict(
                op="member",
                project=state["projects"][0]["id"],
                reviewer=True,
                revision=state["revision"],
            ),
        )
        initial = (directory / "workspace.json").read_bytes()
        before = db.request("reviewer", "", {})
        with pytest.raises(Conflict):
            db.configure(
                {
                    ("org", "desk", "staging"): ("d" * 64, "e" * 64),
                    ("org", "other", "production"): ("a" * 64, "f" * 64),
                }
            )
        assert (directory / "workspace.json").read_bytes() == initial
        assert db.request("reviewer", "", {}) == before
    finally:
        db.close()
