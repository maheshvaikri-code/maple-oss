"""Exercise the private POSIX relay with independent SQLite connections."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import Any, Callable
from uuid import uuid4

import network_relay
import pytest
from network_relay import Relay

Job = dict[str, Any]
DOMAIN = "partner.test"
TOPIC = "delivery"
TENANT = "lab"
OWNER = "alice"


@pytest.fixture
def relay(tmp_path: Path) -> Relay:
    tmp_path.chmod(0o700)
    return Relay(tmp_path / "relay.db")


def offer(relay: Relay) -> Job:
    relay.register(TENANT, "pat", TOPIC, DOMAIN)
    return relay.submit(TENANT, OWNER, str(uuid4()), TOPIC)


def accept(relay: Relay) -> str:
    job = offer(relay)
    accepted = relay.accept(TENANT, "pat", job["id"], 0, TOPIC)
    assert accepted["revision"] == 1 and accepted["state"] == "accepted"
    return str(job["id"])


def test_reject_unsafe_storage(tmp_path: Path) -> None:
    path = tmp_path / "db"
    tmp_path.chmod(0o755)
    with pytest.raises(PermissionError):
        Relay(path)
    assert not path.exists()
    tmp_path.chmod(0o700)
    relay = Relay(path)
    assert path.stat().st_mode & 0o777 == 0o600
    link = tmp_path / "alias"
    link.symlink_to(path)
    with pytest.raises(PermissionError):
        Relay(link)
    path.chmod(0o644)
    with pytest.raises(PermissionError):
        relay.snapshot(TENANT)


@pytest.mark.parametrize("invalid", ["", "π", "a" * 129, "x\n", None, True, []])
def test_validation_without_mutation(relay: Relay, invalid: Any) -> None:
    before = relay.snapshot(TENANT)
    with pytest.raises(ValueError):
        relay.snapshot(invalid)
    with pytest.raises(ValueError):
        relay.register(TENANT, invalid, TOPIC, DOMAIN)
    with pytest.raises(ValueError):
        relay.register(TENANT, "pat", invalid, DOMAIN)
    with pytest.raises(ValueError):
        relay.submit(TENANT, OWNER, invalid, TOPIC)
    with pytest.raises(ValueError):
        relay.configure(TENANT, invalid, 1, False)
    with pytest.raises(ValueError):
        relay.configure(TENANT, 0, invalid, False)
    with pytest.raises(ValueError):
        relay.tick(TENANT, invalid, 0, lambda _: "review")
    assert relay.snapshot(TENANT) == before


def test_drift_expiry_renewal_and_retry(
    relay: Relay, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 10**12
    monkeypatch.setattr(network_relay, "_now_ms", lambda: now)
    key = str(uuid4())
    with pytest.raises(PermissionError):
        relay.register(TENANT, "pat", TOPIC, "partner.test.fake")
    relay.register(TENANT, OWNER, TOPIC, DOMAIN)
    relay.register("other", "pat", TOPIC, DOMAIN)
    relay.register(TENANT, "pat", "billing", DOMAIN)
    with pytest.raises(RuntimeError):
        relay.submit(TENANT, OWNER, key, TOPIC)
    assert not relay.snapshot(TENANT)["jobs"]
    peer = relay.register(TENANT, "pat", TOPIC, DOMAIN)
    job = relay.submit(TENANT, OWNER, key, TOPIC)
    assert job["created_ms"] == job["updated_ms"] == now
    now += 300_000
    assert not relay.snapshot(TENANT)["peers"]
    assert relay.submit(TENANT, OWNER, key, TOPIC) == job
    with pytest.raises(PermissionError):
        relay.accept(TENANT, "pat", job["id"], 0, TOPIC)
    relay.register(TENANT, "pat", "access", DOMAIN)
    with pytest.raises(PermissionError):
        relay.accept(TENANT, "pat", job["id"], 0, TOPIC)
    renewed = relay.register(TENANT, "pat", TOPIC, DOMAIN)
    assert renewed["revision"] == peer["revision"] + 2
    accepted = relay.accept(TENANT, "pat", job["id"], 0, TOPIC)
    assert accepted["updated_ms"] == now and accepted["created_ms"] == now - 300_000


def test_assignment_and_scope(relay: Relay) -> None:
    job = offer(relay)
    uid = job["id"]
    with pytest.raises(RuntimeError):
        relay.reassign(TENANT, OWNER, uid, 0)
    relay.register(TENANT, "bob", TOPIC, DOMAIN)
    with pytest.raises(PermissionError):
        relay.reassign(TENANT, "bob", uid, 0)
    with pytest.raises(LookupError):
        relay.accept("other", "pat", uid, 0, TOPIC)
    with pytest.raises(PermissionError):
        relay.accept(TENANT, "pat", uid, 0, "access")
    with pytest.raises(RuntimeError):
        relay.submit(TENANT, OWNER, job["key"], "access")
    with pytest.raises(RuntimeError):
        relay.submit(TENANT, OWNER, str(uuid4()), TOPIC, uid)
    assert relay.snapshot(TENANT)["jobs"] == [job]
    assert relay.reassign(TENANT, OWNER, uid, 0)["peer"] == "bob"
    with pytest.raises(PermissionError):
        relay.accept(TENANT, "pat", uid, 1, TOPIC)
    with pytest.raises(RuntimeError):
        relay.accept(TENANT, "bob", uid, 0, TOPIC)
    relay.accept(TENANT, "bob", uid, 1, TOPIC)
    with pytest.raises(RuntimeError):
        relay.reassign(TENANT, OWNER, uid, 2)
    assert relay.submit(TENANT, "another", job["key"], TOPIC)["id"] != uid
    relay.register("other", "pat", TOPIC, DOMAIN)
    assert relay.submit("other", OWNER, job["key"], TOPIC)["id"] != uid


def test_pause_rollback_and_branch(relay: Relay) -> None:
    assert relay.configure(TENANT, 0, 2, True)["revision"] == 1
    uid = accept(relay)
    with pytest.raises(RuntimeError):
        relay.configure(TENANT, 0, 1, False)
    with pytest.raises(RuntimeError):
        relay.tick(TENANT, uid, 1, lambda _: pytest.fail("paused"))
    snap = relay.configure(TENANT, 1, 1, False)
    assert snap["jobs"][0]["release"] == 2 and snap["release"] == 1
    assert relay.snapshot("other")["revision"] == 0
    assert relay.tick(TENANT, uid, 1, lambda _: "review")["state"] == "review"
    assert relay.decide(TENANT, uid, 3, True, lambda _: None)["state"] == "completed"
    with pytest.raises(PermissionError):
        relay.submit(TENANT, "mallory", str(uuid4()), TOPIC, uid)
    branch = relay.submit(TENANT, OWNER, str(uuid4()), TOPIC, uid)
    assert branch["release"] == 1 and branch["parent"] == uid
    with pytest.raises(RuntimeError):
        relay.submit(TENANT, OWNER, branch["key"], TOPIC)


@pytest.mark.parametrize("failure", ["exception", "invalid", "held", "decision"])
def test_hold_is_permanent(relay: Relay, failure: str) -> None:
    uid = accept(relay)

    def fail(_: Job) -> str:
        raise OSError("lost reply")

    if failure == "decision":
        relay.tick(TENANT, uid, 1, lambda _: "review")

        def broken_apply(job: Job) -> None:
            fail(job)

        result = relay.decide(TENANT, uid, 3, True, broken_apply)
    else:
        result = relay.tick(
            TENANT, uid, 1, fail if failure == "exception" else lambda _: failure
        )
    assert result["state"] == "held"
    with pytest.raises(RuntimeError):
        relay.tick(TENANT, uid, result["revision"], lambda _: pytest.fail("replayed"))
    with pytest.raises(RuntimeError):
        relay.decide(
            TENANT, uid, result["revision"], True, lambda _: pytest.fail("replayed")
        )
    assert relay.snapshot(TENANT)["jobs"] == [result]


def test_races_and_reopen(relay: Relay, tmp_path: Path) -> None:
    other = Relay(tmp_path / "relay.db")
    relay.register(TENANT, "pat", TOPIC, DOMAIN)
    key = str(uuid4())

    def race(action: Callable[[Relay], Job]) -> list[str]:
        barrier = Barrier(2, timeout=5)

        def attempt(host: Relay) -> str:
            barrier.wait()
            try:
                return str(action(host)["state"])
            except RuntimeError:
                return "stale"

        with ThreadPoolExecutor(max_workers=2) as pool:
            return sorted(pool.map(attempt, [relay, other]))

    assert race(lambda r: r.submit(TENANT, OWNER, key, TOPIC)) == ["offered", "offered"]
    (job,) = relay.snapshot(TENANT)["jobs"]
    uid = job["id"]
    assert race(lambda r: r.accept(TENANT, "pat", uid, 0, TOPIC)) == [
        "accepted",
        "stale",
    ]
    calls = []

    def record(claim: Job) -> None:
        calls.append(claim["state"])
        assert other.snapshot(TENANT)["jobs"] == [claim]
        claim.clear()

    def run(claim: Job) -> str:
        record(claim)
        return "review"

    assert race(lambda r: r.tick(TENANT, uid, 1, run)) == ["review", "stale"]
    assert race(lambda r: r.decide(TENANT, uid, 3, False, record)) == [
        "denied",
        "stale",
    ]
    assert calls == ["running", "deciding"]
    assert (
        Relay(tmp_path / "relay.db").submit(TENANT, OWNER, key, TOPIC)["state"]
        == "denied"
    )


def test_caps_preserve_retries(relay: Relay, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(network_relay, "_MAX_JOBS", 1)
    monkeypatch.setattr(network_relay, "_MAX_PEERS", 1)
    job = offer(relay)
    with pytest.raises(RuntimeError):
        relay.register(TENANT, "bob", TOPIC, DOMAIN)
    with pytest.raises(RuntimeError):
        relay.submit(TENANT, OWNER, str(uuid4()), TOPIC)
    assert relay.register(TENANT, "pat", TOPIC, DOMAIN)["revision"] == 1
    assert relay.submit(TENANT, OWNER, job["key"], TOPIC) == job


@pytest.mark.parametrize("phase", ["running", "deciding"])
def test_interrupted_callback_stays_fenced(
    relay: Relay, tmp_path: Path, phase: str
) -> None:
    uid = accept(relay)

    def interrupt(_: Job) -> str:
        raise SystemExit(1)

    if phase == "running":
        with pytest.raises(SystemExit):
            relay.tick(TENANT, uid, 1, interrupt)
    else:
        relay.tick(TENANT, uid, 1, lambda _: "review")

        def abort(job: Job) -> None:
            interrupt(job)

        with pytest.raises(SystemExit):
            relay.decide(TENANT, uid, 3, True, abort)
    restored = Relay(tmp_path / "relay.db")
    (claim,) = restored.snapshot(TENANT)["jobs"]
    assert claim["state"] == phase
    with pytest.raises(RuntimeError):
        restored.tick(TENANT, uid, claim["revision"], lambda _: pytest.fail("replayed"))
    with pytest.raises(RuntimeError):
        restored.decide(
            TENANT, uid, claim["revision"], False, lambda _: pytest.fail("replayed")
        )


def test_reject_malformed_keys_and_boolean_coercion(relay: Relay) -> None:
    uid = accept(relay)
    before = relay.snapshot(TENANT)
    for key in (
        "ABCDEF12-1234-4aaa-8aaa-123456789012",
        "00000000-0000-1000-8000-000000000000",
        uid,
    ):
        with pytest.raises(ValueError):
            relay.submit(TENANT, OWNER, key, TOPIC)
    invalid: Any = 1
    with pytest.raises(ValueError):
        relay.configure(TENANT, 0, 1, invalid)
    with pytest.raises(ValueError):
        relay.decide(TENANT, uid, 1, invalid, lambda _: pytest.fail("invalid"))
    with pytest.raises(ValueError):
        relay.tick(TENANT, uid, True, lambda _: pytest.fail("invalid"))
    with pytest.raises(RuntimeError):
        relay.decide(TENANT, uid, 1, True, lambda _: pytest.fail("premature"))
    assert relay.snapshot(TENANT) == before
