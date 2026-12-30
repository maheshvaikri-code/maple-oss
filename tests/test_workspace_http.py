"""Black-box checks of the private Workspace listener and AG-UI projection."""

from __future__ import annotations

import json
import threading
from http.client import HTTPConnection
from typing import Any, Iterator

import pytest

from tools.workspace import Server


@pytest.fixture
def lab() -> Iterator[Server]:
    with Server() as server:
        worker = threading.Thread(target=server.serve_forever, args=(0.02,))
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join(3)
            assert not worker.is_alive()


def post(
    lab: Server,
    path: str,
    body: Any,
    role: str = "author",
    status: int = 200,
    **extra: str,
) -> Any:
    conn = HTTPConnection("127.0.0.1", lab.server_port, timeout=4)
    headers = {
        "Authorization": "Bearer " + lab.tokens.get(role, "wrong"),
        "Content-Type": "application/json",
        **extra,
    }
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    try:
        conn.request("POST", path, data, headers)
        res = conn.getresponse()
        assert res.status == status
        assert res.getheader("Cache-Control") == "no-store"
        assert res.getheader("Access-Control-Allow-Origin") is None
        raw = res.read()
        if status == 200 and path in ("/agent", "/turn"):
            assert res.headers.get_content_type() == "text/event-stream"
            assert raw.endswith(b"\n\n")
            frames = raw.split(b"\n\n")[:-1]
            assert all(line.startswith(b"data:") for line in frames)
            return [json.loads(line[5:]) for line in frames]
        assert res.headers.get_content_type() == "application/json"
        return json.loads(raw)
    finally:
        conn.close()


def request() -> dict[str, Any]:
    return dict(
        threadId="t1",
        runId="r1",
        protocolVersion="1.0",
        state={},
        context=[],
        tools=[],
        forwardedProps={},
        messages=[dict(role="user", id="m1", content="How do I reset my password?")],
    )


def test_ticket(lab: Server) -> None:
    events = post(lab, "/agent", request())
    assert events[0]["type"] == "RUN_STARTED"
    assert events[-1]["type"] == "RUN_FINISHED"
    assert events[-1]["threadId"] == "t1" and events[-1]["runId"] == "r1"
    assert post(lab, "/state", {}, "reviewer")["items"] == []
    (draft,) = post(lab, "/state", {})["items"]
    assert draft["source"] and draft["status"] == "draft"
    assert draft["draft"] == "".join(e.get("delta", "") for e in events)
    submit = dict(
        threadId="t1", revision=draft["revision"], action="submit", draft="Revised."
    )
    post(lab, "/decision", submit, "reviewer", 403)
    (pending,) = post(lab, "/decision", submit)["items"]
    decision = dict(threadId="t1", revision=pending["revision"], action="approve")
    post(lab, "/decision", decision, status=403)
    post(lab, "/decision", dict(decision, revision=0), "reviewer", 400)
    done = post(lab, "/decision", decision, "reviewer")["items"][0]
    assert done["status"] == "completed" and done["receipt"]
    assert done["draft"] == "Revised."
    post(lab, "/decision", decision, "reviewer", 409)
    post(lab, "/agent", request())
    assert post(lab, "/state", {})["items"] == [done]


@pytest.mark.parametrize(
    "headers",
    [
        {"Host": "untrusted.invalid"},
        {"Origin": "https://untrusted.invalid"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
    ],
)
def test_boundary(lab: Server, headers: dict[str, str]) -> None:
    post(lab, "/agent", request(), status=403, **headers)
    assert not post(lab, "/state", {})["items"]


def test_invalid(lab: Server, capsys: pytest.CaptureFixture[str]) -> None:
    post(lab, "/agent", request(), "unknown", 403)
    post(lab, "/agent", request(), "reviewer", 403)
    post(lab, "/agent", dict(request(), tools=[{}]), status=400)
    post(lab, "/state", {"role": "reviewer"}, status=400)
    post(lab, "/state", {}, status=400, **{"Content-Type": "text/plain"})
    for raw in (b'{"id":0,"id":1}', b"[]", b"\xff", b" " * 17000 + b"{}"):
        assert post(lab, "/state", raw, status=400) == {"error": "invalid"}
    assert not post(lab, "/state", {})["items"]
    assert not any(capsys.readouterr())


def test_static(lab: Server) -> None:
    for path in (
        "/",
        "/workspace.js",
        "/workspace.css",
        "/logo-light.png",
        "/logo-dark.png",
        "/../README.md",
    ):
        conn = HTTPConnection("127.0.0.1", lab.server_port, timeout=4)
        try:
            conn.request("GET", path)
            res = conn.getresponse()
            assert res.status == (404 if ".." in path else 200)
            assert "frame-ancestors 'none'" in res.headers["Content-Security-Policy"]
            data = res.read()
            assert data and not any(key.encode() in data for key in lab.tokens.values())
        finally:
            conn.close()


def test_followup_and_observe(lab: Server) -> None:
    post(lab, "/metrics", {}, "unknown", 403)
    post(lab, "/metrics", {"threadId": "t1"}, status=400)
    assert post(lab, "/metrics", {}) == dict(requests=0, errors=0, lookups=0)
    first = post(lab, "/turn", request())
    assert first[-2]["type"] == "STATE_SNAPSHOT"
    assert first[-2]["snapshot"]["revision"] == 1
    second = dict(
        request(),
        runId="r2",
        parentRunId="r1",
        messages=[dict(id="m2", role="user", content="How do I track it?")],
    )
    follow = post(lab, "/turn", second)
    assert follow[-2]["snapshot"]["source"] == "Order tracking"
    assert follow[-2]["snapshot"]["revision"] == 2
    assert post(lab, "/turn", second) == follow
    assert post(lab, "/metrics", {}) == dict(requests=3, errors=0, lookups=3)
    post(lab, "/turn", dict(second, runId="r3"), status=409)
    post(lab, "/turn", second, "reviewer", 403)
    post(lab, "/turn", dict(second, tools=[{"name": "send"}]), status=400)
    assert post(lab, "/state", {}, "reviewer")["items"] == []
    (item,) = post(lab, "/state", {})["items"]
    assert item["history"][0]["runId"] == "r1"
    assert item["revision"] == 2
    post(
        lab,
        "/decision",
        dict(action="submit", revision=1, threadId="t1", draft="old"),
        status=409,
    )
    post(
        lab,
        "/decision",
        dict(action="submit", revision=2, threadId="t1", draft="edited"),
    )
    (review,) = post(lab, "/state", {}, "reviewer")["items"]
    assert not review.get("history") and review["draft"] == "edited"
    post(lab, "/turn", dict(second, runId="r3", parentRunId="r2"), status=409)
    assert post(lab, "/metrics", {}) == dict(requests=9, errors=5, lookups=5)
    post(
        lab, "/decision", dict(action="approve", revision=3, threadId="t1"), status=403
    )
    assert post(lab, "/metrics", {}, "reviewer") == dict(
        requests=10, errors=6, lookups=5
    )


@pytest.mark.parametrize(
    "failure", [OSError("private diagnostic"), PermissionError(13, "private path")]
)
def test_store_failure(
    lab: Server, monkeypatch: pytest.MonkeyPatch, failure: OSError
) -> None:
    def fail(*args: Any) -> None:
        raise failure

    monkeypatch.setattr(lab.workspace, "create", fail)
    assert post(lab, "/turn", request(), status=503) == {"error": "unavailable"}
    assert post(lab, "/state", {})["items"] == []
