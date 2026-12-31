"""Integration tests for private synthetic execution and recovery."""

from __future__ import annotations

import multiprocessing
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from maple.agent_harness import AgentHarness
from maple.agent_harness._journal import Journal
from maple.agent_harness._lab import ARTICLES, GRANTS, _count, specialist
from maple.llm.registry import LLMProviderRegistry

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private POSIX lab")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    tmp_path.chmod(0o700)
    return tmp_path / "agent.sqlite"


@pytest.mark.parametrize("goal", ARTICLES)
def test_host(path: Path, goal: str) -> None:
    providers = LLMProviderRegistry._providers.copy()
    host = AgentHarness.synthetic(path)
    uid = host.submit("alice", goal, "k")["id"]
    assert host.step("alice", uid, 0)["status"] == "queued"
    host = AgentHarness.synthetic(path)
    with pytest.raises(RuntimeError):
        host.step("alice", uid, 0)
    detail = host.step("alice", uid, 2)
    assert detail["status"] == "review"
    assert detail["spent"] == 72
    detail = host.replay("robin", uid)
    assert detail["frames"][0]["text"] == ARTICLES[goal]
    assert "words" in detail["frames"][1]["text"]
    with pytest.raises(PermissionError):
        host.decide("alice", uid, 4, True)
    with pytest.raises(LookupError):
        host.decide("jules", uid, 4, True)
    with pytest.raises(RuntimeError):
        host.decide("robin", uid, 2, True)
    result = host.decide("robin", uid, 4, True)
    child = host.branch("alice", uid, "copy", goal="Review access")
    assert child["parent"] == uid and not child["frames"]
    assert child["reviewer"] is None and not child["spent"]
    assert host.replay("robin", uid) == result
    assert host.submit("alice", goal, "k") == result
    assert not host.history("bob")
    assert LLMProviderRegistry._providers == providers


def _crash(path: Path, uid: str) -> None:
    Journal(path).claim("red", uid, 0)
    os._exit(17)


def test_process_loss_after_claim(path: Path) -> None:
    host = AgentHarness.synthetic(path)
    uid = host.submit("alice", "Review billing", "lost")["id"]
    process = multiprocessing.get_context("spawn").Process(
        target=_crash, args=(path, uid)
    )
    process.start()
    process.join(15)
    if process.is_alive():
        process.terminate()
        process.join()
    assert process.exitcode == 17
    reopened = AgentHarness.synthetic(path)
    assert reopened.replay("alice", uid)["spent"] == 128
    for revision in [0, 1]:
        with pytest.raises(RuntimeError):
            reopened.step("alice", uid, revision)


def test_reject_policy_drift_and_over_budget(path: Path) -> None:
    def build(version: str) -> AgentHarness:
        return AgentHarness(
            path,
            version=version,
            grants=GRANTS,
            team=("first",),
            skills={"first": lambda *_: "Retrieve the policy."},
            routes=(("local", specialist),),
            reserve=127,
        )

    host = build("one")
    with pytest.raises(RuntimeError):
        build("two")
    uid = host.submit("alice", "Review delivery", "huge")["id"]
    held = host.step("alice", uid, 0)
    assert held["status"] == "held" and held["spent"] == 127


def test_untrusted_requests(path: Path) -> None:
    host = AgentHarness.synthetic(path)
    with pytest.raises(PermissionError):
        host.submit("robin", "Review delivery", "k")
    with pytest.raises(PermissionError):
        host.history("unknown")
    run = host.submit("alice", "arbitrary input", "k")
    held = host.step("alice", run["id"], 0)
    assert held["status"] == "held" and held["frames"] == []


def test_allowlist() -> None:
    assert _count("bytes", b"$HOME; echo abc") == 15
    with pytest.raises(ValueError):
        _count("../file", b"a")
    with pytest.raises(ValueError):
        _count("words", b"a" * 4097)


def test_concurrent_reviewed_sessions(path: Path) -> None:
    host = AgentHarness.synthetic(path)

    def exercise(index: int) -> str:
        uid = host.submit("alice", "Review access", str(index))["id"]
        host.step("alice", uid, 0)
        host.step("alice", uid, 2)
        return str(host.decide("robin", uid, 4, False)["status"])

    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(exercise, range(16))) == ["denied"] * 16
    assert len(host.history("robin")) == 16


def test_disclosure_requires_approval_including_redelivery(path: Path) -> None:
    host = AgentHarness.synthetic(path)
    goal = "Review access"
    uid = host.submit("alice", goal, "one")["id"]

    def withheld(record: dict) -> None:
        assert record["frames"]
        for frame in record["frames"]:
            assert frame["text"] == "Output withheld until approval."

    withheld(host.step("alice", uid, 0))
    withheld(host.step("alice", uid, 2))
    withheld(host.history("alice")[0])
    withheld(host.submit("alice", goal, "one"))
    assert host.replay("robin", uid)["frames"][0]["text"] == ARTICLES[goal]
    host.decide("robin", uid, 4, True)
    assert host.replay("alice", uid)["frames"][0]["text"] == ARTICLES[goal]
    branch = host.branch("alice", uid, "two")["id"]
    host.step("alice", branch, 0)
    host.step("alice", branch, 2)
    host.decide("robin", branch, 4, False)
    withheld(host.branch("alice", uid, "two"))
    withheld(host.replay("alice", branch))
    withheld(host.history("alice")[0])
