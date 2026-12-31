"""State, role and isolation invariants for Studio's managed agents."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

from tools import _studio_fleet_runtime as runtime
from tools._studio_directory import Conflict
from tools._studio_fleet import Fleet

_CONFIG = dict(
    name="Desk",
    pattern="researcher",
    model="concise",
    tool="lookup",
    skill="summarize",
    knowledge="access",
    memory="session",
    guardrail="citations",
    prompt="Review {topic}",
)


class Catalog:
    def __init__(self) -> None:
        self.fleet = Fleet()
        self.limits = dict(used=0, limit=32, paused=False, staging=True)
        self.revision = 0
        self.key = self.write("create", **_CONFIG)["id"]

    def read(self, role: str = "author") -> dict[str, Any]:
        return self.fleet.request(role, {}, self.limits)

    def write(self, op: str, **fields: Any) -> dict[str, Any]:
        body = dict(
            op=op,
            fields=fields,
            revision=self.revision,
            id="" if op == "create" else self.key,
        )
        role = "reviewer" if op == "decide" else "author"
        result = self.fleet.request(role, body, self.limits)
        self.revision += 1
        assert result["revision"] == self.revision
        agents: list[dict[str, Any]] = result["agents"]
        return next(a for a in agents if a["id"] == result["audit"][0]["id"])

    def propose(self, count: int = 2) -> None:
        self.write("test", topic="access")
        self.write("stage", replicas=2)
        self.write("submit", replicas=count)


@pytest.fixture
def lab() -> Catalog:
    return Catalog()


def test_rejection_is_atomic(lab: Catalog) -> None:
    before = lab.read()
    command = dict(op="archive", revision=1, id=lab.key, fields={})
    body: dict[str, Any]
    for body in (
        dict(command, extra=True),
        dict(command, revision=True),
        dict(command, id=[]),
        dict(command, op=[]),
        dict(command, op="operate", fields=[]),
        dict(command, fields={"extra": True}),
    ):
        with pytest.raises(ValueError):
            lab.fleet.request("author", body, lab.limits)
    with pytest.raises(PermissionError):
        lab.read("read")
    with pytest.raises(PermissionError):
        lab.fleet.request("reviewer", command, lab.limits)
    with pytest.raises(Conflict):
        lab.fleet.request("author", dict(command, revision=0), lab.limits)
    invalid: object
    for invalid in (0, True, 1.5, 5, "2", []):
        with pytest.raises(ValueError):
            lab.write("stage", replicas=invalid)
    with pytest.raises(ValueError):
        lab.write("test", topic="é" * 65)
    assert lab.read() == before


def test_independent_history_and_archive(lab: Catalog) -> None:
    with pytest.raises(Conflict):
        lab.write("clone", name="DESK")
    second = lab.write("clone", name="Second")
    assert second["id"] != lab.key
    assert second["versions"] == [dict(_CONFIG, name="Second")]
    assert second["test"] is second["review"] is second["release"] is None
    with pytest.raises(Conflict):
        lab.write("save", **dict(_CONFIG, name="second"))
    lab.write("save", **dict(_CONFIG, model="detailed"))
    restored = lab.write("restore", version=1)
    assert restored["versions"] == [_CONFIG, dict(_CONFIG, model="detailed"), _CONFIG]
    restored["versions"][0]["name"] = "tamper"
    assert lab.write("archive")["archived"]
    with pytest.raises(Conflict):
        lab.write("save", **_CONFIG)
    assert lab.write("unarchive")["versions"][0] == _CONFIG
    assert lab.read()["agents"][1] == second


def test_review_and_new_evidence(lab: Catalog) -> None:
    with pytest.raises(Conflict):
        lab.write("stage", replicas=1)
    lab.propose()
    cases: list[tuple[str, dict[str, Any]]] = [
        ("archive", {}),
        ("save", _CONFIG),
        ("restore", dict(version=1)),
        ("stage", dict(replicas=1)),
        ("promote", {}),
        ("operate", dict(environment="staging", action="restart")),
    ]
    for op, fields in cases:
        with pytest.raises(Conflict):
            lab.write(op, **fields)
    with pytest.raises(ValueError):
        lab.write("decide", approve=1)
    lab.write("decide", approve=False)
    with pytest.raises(Conflict):
        lab.write("promote")
    lab.write("submit", replicas=2)
    lab.write("cancel")
    with pytest.raises(Conflict):
        lab.write("decide", approve=True)
    lab.write("submit", replicas=2)
    lab.write("decide", approve=True)
    assert lab.write("test", topic="access")["review"] is None
    lab.write("submit", replicas=1)
    lab.write("decide", approve=True)
    failed = lab.write("test", topic="unsafe")
    assert not failed["test"]["passed"] and failed["review"] is None
    assert failed["metrics"]["failures"] == 1 and failed["metrics"]["runs"] == 3
    assert failed["metrics"]["tokens"] == failed["metrics"]["costMicros"] > 0
    for op in ("stage", "submit"):
        with pytest.raises(Conflict):
            lab.write(op, replicas=1)


def test_release_is_pinned_and_restores_approved_capacity(lab: Catalog) -> None:
    lab.propose()
    lab.write("decide", approve=True)
    lab.write("promote")
    with pytest.raises(Conflict):
        lab.write("promote")
    lab.write("operate", environment="release", action="scale", replicas=1)
    lab.write("save", **dict(_CONFIG, model="detailed"))
    assert (
        lab.write("invoke", environment="release", topic="access")["last"]["version"]
        == 1
    )
    lab.propose(4)
    lab.write("decide", approve=True)
    lab.write("promote")
    lab.write("operate", environment="release", action="stop")
    with pytest.raises(Conflict):
        lab.write("invoke", environment="release", topic="access")
    previous = lab.write("operate", environment="release", action="rollback")["release"]
    assert previous["version"] == previous["replicas"] == 1
    assert not previous["running"] and previous["capacity"] == 2
    lab.write("operate", environment="release", action="start")
    with pytest.raises(Conflict):
        lab.write("operate", environment="release", action="scale", replicas=3)
    lab.write("operate", environment="release", action="scale", replicas=2)
    assert (
        lab.write("operate", environment="release", action="rollback")["release"]
        is None
    )


def test_memory_isolation_and_redaction(lab: Catalog) -> None:
    lab.propose()
    lab.write("decide", approve=True)
    lab.write("promote")
    with patch.object(runtime, "execute", wraps=runtime.execute) as turn:
        for number in range(11):
            last = lab.write("invoke", environment="staging", topic=f"access {number}")[
                "last"
            ]
            assert last["instance"] == number % 2 + 1
            previous = list(range(number % 2, number, 2))[-4:]
            assert turn.call_args.args[2] == [f"access {n}" for n in previous]
        lab.write("invoke", environment="release", topic="access")
        assert turn.call_args.args[2] == []
        lab.write("operate", environment="staging", action="restart")
        lab.write("invoke", environment="staging", topic="access")
        assert turn.call_args.args[2] == []
    for role in ("author", "reviewer"):
        snapshot = lab.read(role)
        agent = snapshot["agents"][0]
        assert "_sessions" not in agent["staging"] and "_test" not in agent
        assert "access" not in str(snapshot["audit"])
        for evidence in (agent["test"], agent["last"]):
            assert evidence["passed"]
            for field in ("output", "trace"):
                assert (field in evidence) == (role == "author")


def test_disabled_rolls_back_and_revokes(lab: Catalog) -> None:
    lab.propose()
    lab.write("decide", approve=True)
    lab.limits.update(used=32)
    with pytest.raises(Conflict):
        lab.write("promote")
    lab.limits.update(used=0, staging=False)
    with pytest.raises(Conflict):
        lab.write("promote")
    with pytest.raises(Conflict):
        lab.write("operate", environment="staging", action="restart")
    stopped = lab.write("operate", environment="staging", action="stop")
    assert stopped["review"] is None
    assert (
        lab.write("operate", environment="staging", action="rollback")["staging"]
        is None
    )


def test_limits_preserve_live_state(lab: Catalog) -> None:
    for n in range(15):
        lab.write("clone", name=f"Agent{n}")
    with pytest.raises(Conflict):
        lab.write("clone", name="OneTooMany")
    for _ in range(31):
        lab.write("restore", version=1)
    with pytest.raises(Conflict):
        lab.write("save", **_CONFIG)
    snapshot = lab.read()
    assert (
        len(snapshot["agents"]) == 16 and len(snapshot["agents"][0]["versions"]) == 32
    )
    assert [entry["revision"] for entry in snapshot["audit"]] == list(range(47, 15, -1))


@pytest.mark.parametrize("action", ["stop", "rollback"])
def test_archive_cannot_revive_approval(lab: Catalog, action: str) -> None:
    lab.propose()
    lab.write("decide", approve=True)
    with pytest.raises(Conflict):
        lab.write("archive")
    lab.write("operate", environment="staging", action=action)
    lab.write("archive")
    assert lab.write("unarchive")["review"] is None
    lab.write("stage", replicas=1)
    with pytest.raises(Conflict):
        lab.write("promote")
