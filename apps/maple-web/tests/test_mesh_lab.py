"""Exercise the private network through real local requests and browser-free races."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from typing import Any
from uuid import uuid4

import mesh_host
import mesh_lab
import pytest
from mesh_host import Host

from maple.agent_harness._lab import ARTICLES
from maple.observe import Event


def test_private_network_http() -> None:
    with mesh_lab.lab() as (origin, sessions):
        codes = sessions.issue(resume=True)
        tokens: dict[str, str] = {}

        def request(
            user: str,
            action: str,
            expected: int = 200,
            source: str = origin,
            **body: Any,
        ) -> dict[str, Any]:
            headers = {"Origin": source, "Content-Type": "application/json"}
            if user:
                headers["Authorization"] = "Bearer " + tokens[user]
            conn = HTTPConnection(origin.split("//")[1], timeout=5)
            try:
                conn.request("POST", "/api/" + action, json.dumps(body), headers)
                response = conn.getresponse()
                raw = response.read()
                assert response.status == expected
                assert not any(c.encode() in raw for c in codes.values())
                assert response.getheader("Cache-Control") == "no-store"
                result: dict[str, Any] = json.loads(raw)
                return result
            finally:
                conn.close()

        request("", "exchange", 403, source="https://partner.test", code=codes["pat"])
        request("", "snapshot", 401)
        grants = {}
        for user in ("alice", "pat", "lee", "sam", "robin", "bob", "kim", "jules"):
            grants[user] = request("", "exchange", code=codes[user])
            tokens[user] = grants[user]["token"]
        request("", "exchange", 403, code=codes["alice"])
        renewed = request("", "exchange", code=codes["resume"])
        request("alice", "snapshot", 401)
        assert grants["alice"]["scope"] == renewed["scope"] != grants["bob"]["scope"]
        tokens["alice"] = renewed["token"]
        request("alice", "register", 403, topic="access")
        request("pat", "register", 400, topic="access", domain="partner.test")
        request("pat", "register", topic="access")
        request("lee", "register", topic="access")
        request("alice", "configure", 403, revision=0, release=2, paused=False)
        request("sam", "configure", revision=0, release=2, paused=False)
        key = str(uuid4())
        offer = request("alice", "submit", topic="access", key=key)
        assert offer["release"] == 2 and offer["peer"] == "lee"
        uid = offer["id"]
        assert request("alice", "submit", topic="access", key=key) == offer
        request("alice", "submit", 409, topic="billing", key=key)
        assert not request("bob", "snapshot")["jobs"]
        request("alice", "reassign", id=uid, revision=0)
        request("lee", "accept", 403, id=uid, revision=1, topic="access")
        request("pat", "accept", id=uid, revision=1, topic="access")
        request("sam", "configure", revision=1, release=1, paused=True)
        request("sam", "tick", 409, id=uid, revision=2)
        request("sam", "configure", revision=2, release=1, paused=False)
        request("alice", "tick", 403, id=uid, revision=2)
        request("kim", "tick", 404, id=uid, revision=2)
        job = request("sam", "tick", id=uid, revision=2)
        assert job["state"] == "review" and job["release"] == 2
        request("sam", "tick", 409, id=uid, revision=2)
        for name in ("alice", "sam", "pat"):
            assert request(name, "snapshot")["jobs"][0]["frames"] == []
        frames = request("robin", "snapshot")["jobs"][0]["frames"]
        assert len(frames) == 3 and frames[0]["text"] == ARTICLES["Review access"]
        assert (
            frames[2]["text"]
            == "Both records match the access handbook. No action was sent."
        )
        decision = dict(id=uid, revision=4, approved=True)
        request("alice", "decide", 403, **decision)
        request("jules", "decide", 404, **decision)
        request("robin", "decide", **decision)
        request("robin", "decide", 409, **decision)
        assert request("alice", "snapshot")["jobs"][0]["frames"] == frames
        child = request("alice", "branch", key=str(uuid4()), id=uid)
        assert child["release"] == 1 and child["parent"] == uid
        request("alice", "events", 403)
        events = request("sam", "events")["events"]
        assert len(events) == 2 and events[1]["score_bp"] == 10000
        for item in events:
            assert Event(**item).trace_id == uid
            assert "access" not in json.dumps(item)
        request("alice", "logout")
        request("alice", "snapshot", 401)


@pytest.fixture
def host(tmp_path: Path) -> Host:
    tmp_path.chmod(0o700)
    host = Host(tmp_path)
    host.relay.register("red", "pat", "delivery", "partner.test")
    return host


def accepted(host: Host) -> str:
    job = host.relay.submit("red", "alice", str(uuid4()), "delivery")
    host.relay.accept("red", "pat", job["id"], 0, "delivery")
    return str(job["id"])


def test_restart_and_deny(host: Host, tmp_path: Path) -> None:
    uid = accepted(host)
    assert host.tick("red", uid, 1)["state"] == "review"
    restored = Host(tmp_path)
    assert restored.decide("red", "robin", uid, 3, False)["state"] == "denied"
    assert not host.snapshot("red", "alice")["jobs"][0]["frames"]
    assert not restored.snapshot("red", "robin")["jobs"][0]["frames"]
    with pytest.raises(RuntimeError):
        restored.tick("red", uid, 1)
    with restored.relay._transaction("red", readonly=True) as db:
        rows = list(
            db.execute("SELECT actor,event,request FROM lookups ORDER BY rowid")
        )
        assert [row["event"] for row in rows] == ["start", "success"]
        assert rows[0]["actor"] == "pat" and rows[0]["request"] == rows[1]["request"]


def test_bad_fixture_is_held(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    uid = accepted(host)
    monkeypatch.setattr(
        mesh_host._Handbook,
        "call_tool",
        lambda *args: {"content": [{"type": "text", "text": "private content"}]},
    )
    assert host.tick("red", uid, 1)["state"] == "held"
    with pytest.raises(RuntimeError):
        host.tick("red", uid, 1)
    for role in ("alice", "robin"):
        assert "private content" not in json.dumps(host.snapshot("red", role))
    assert not host._links("red")


def test_session_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    with mesh_lab.lab() as (_, sessions):
        now = mesh_lab.monotonic()
        codes = sessions.issue()
        grant = sessions.exchange("exchange", {"code": codes["alice"]})
        dispatch = sessions.authenticate(grant["token"])
        assert dispatch
        monkeypatch.setattr(mesh_lab, "monotonic", lambda: now + 901)
        assert not sessions.authenticate(grant["token"])
        with pytest.raises(PermissionError):
            dispatch("snapshot", {})
        with pytest.raises(PermissionError):
            sessions.exchange("exchange", {"code": codes["pat"]})


def test_concurrent_sessions(host: Host) -> None:
    def run(_: int) -> str:
        uid = accepted(host)
        assert host.tick("red", uid, 1)["state"] == "review"
        assert host.decide("red", "robin", uid, 3, True)["state"] == "completed"
        return uid

    with ThreadPoolExecutor(4) as workers:
        assert len(set(workers.map(run, range(16)))) == 16
    view = host.snapshot("red", "alice")
    assert view["metrics"] == dict(completed=16, failed=0, passed=16, tokens=16 * 72)
    with host.relay._transaction("red", readonly=True) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT COUNT(*) FROM lookups").fetchone()[0] == 32


def test_verification_rejects_changed_history() -> None:
    with pytest.raises(ValueError):
        mesh_host._verify(
            "Review access",
            ARTICLES["Review access"]
            + "\nPolicy verified (0 words). Request independent sign-off.",
        )
