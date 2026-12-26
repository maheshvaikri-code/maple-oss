"""Synthetic end-to-end operations tests. No upstream systems."""

from __future__ import annotations

import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from threading import Event, Thread
from urllib.parse import urlsplit

import pytest

from maple.autonomy.server import Principal, RunServer, WorkflowRegistry
from maple.connect.contract import ConnectError
from maple.designer.server import serve
from maple.operations.quota import Quota
from maple.operations.runtime import Boundary, Failure
from maple.operations.telemetry import Recorder


@contextmanager
def listening(server, boundary):
    boundary.attach(server)
    with server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(5)


def send(port, token, path="/api", body=b'{"op":"list"}'):
    origin = f"http://127.0.0.1:{port}"
    conn = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request(
            "GET" if body is None else "POST",
            path,
            body,
            {
                "Authorization": "Bearer " + token,
                "Origin": origin,
                "Content-Type": "application/json",
                "X-Request-ID": "untrusted",
            },
        )
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), json.loads(response.read())
    finally:
        conn.close()


def limited(root):
    root.chmod(0o700)
    return Boundary(
        "demo",
        quota=Quota(
            root / "limits.db",
            {"tenant": 10, "service": 5, "actor": 1},
            window_seconds=86400,
        ),
    )


def test_designer_role_admission_and_authentication(tmp_path):
    boundary = limited(tmp_path)
    listener, tokens = serve(tmp_path / "studio.db")
    with listening(listener, boundary) as port:
        assert send(port, "wrong")[0] == 401
        status, headers, _ = send(port, tokens["editor"])
        assert status == 200
        assert headers["X-Request-ID"] != "untrusted"
        status, headers, _ = send(port, tokens["editor"])
        assert status == 429 and int(headers["Retry-After"]) > 0
        assert send(port, tokens["auditor"])[0] == 200
    events = boundary.recorder.snapshot()
    assert [e["status"] for e in events] == [401, 200, 429, 200]
    assert all(token not in str(events) for token in tokens.values())
    assert events[2]["request_id"] == headers["X-Request-ID"]


def test_run_server_resolved_principals_and_drain(tmp_path):
    boundary = limited(tmp_path)
    server = RunServer(
        WorkflowRegistry(),
        auth_principal_resolver=lambda token: (
            Principal(token) if token in ("first", "second") else None
        ),
    )
    boundary.attach(server)
    with server:
        port = urlsplit(server.url).port

        def get(token):
            return send(port, token, "/healthz", None)

        assert get("invalid")[0] == 401
        assert get("first")[0] == 200
        assert get("first")[0] == 429
        assert get("second")[0] == 200
        assert boundary.health.drain(1)
        assert get("second")[0] == 503
    assert [e["status"] for e in boundary.recorder.snapshot()] == [
        401,
        200,
        429,
        200,
        503,
    ]


def test_web_preserves_origin_and_rejects_before_dispatch(tmp_path):
    path = Path(__file__).resolve().parents[2] / "apps/maple-web/gateway.py"
    spec = importlib.util.spec_from_file_location("web_operations", path)
    gateway = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gateway)
    calls = []
    token = "a" * 64
    server = gateway.create_server(
        token, port=0, dispatch=lambda route, body: calls.append(route) or {}
    )
    boundary = limited(tmp_path)
    with listening(server, boundary) as port:
        assert send(port, "b" * 64, "/api/ask")[0] == 401
        assert send(port, token, "/api/ask")[0] == 200
        status, headers, _ = send(port, token, "/api/ask")
        assert status == 429 and int(headers["Retry-After"]) > 0
        assert headers["X-MAPLE-Error"] == "MAPLE_RATE_LIMIT_EXCEEDED"
    assert calls == ["ask"]
    assert [e["status"] for e in boundary.recorder.snapshot()] == [401, 200, 429]


def test_no_replay_or_payload_in_failure():
    calls = []

    def uncertain():
        calls.append(1)
        raise ConnectError("private-secret")

    boundary = Boundary("demo")
    with pytest.raises(Failure) as caught:
        boundary.call("connect", "actor", uncertain)
    assert calls == [1] and caught.value.error["retryable"] is False
    assert "private-secret" not in str(caught.value.error)
    assert caught.value.__context__ is None
    assert (
        caught.value.error["request_id"]
        == boundary.recorder.snapshot()[0]["request_id"]
    )


def test_overload_dependency_and_graceful_shutdown():
    boundary = Boundary("demo", max_active=1)
    entered = Event()
    finish = Event()

    def work():
        entered.set()
        return finish.wait(4)

    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(boundary.call, "workflow", "actor", work)
        assert entered.wait(2)
        with pytest.raises(Failure) as rejected:
            boundary.call("agent", "actor", lambda: pytest.fail("ran"))
        assert rejected.value.status == 503
        assert not boundary.health.drain(0)
        finish.set()
        assert pending.result(timeout=4)
    assert boundary.health.drain(1)
    assert not boundary.health.snapshot()["ready"]


def test_telemetry_loss_does_not_replay():
    def unavailable(line):
        raise RuntimeError("private")

    boundary = Boundary("demo", recorder=Recorder(sink=unavailable))
    assert boundary.call("bot", "actor", lambda: 42) == 42
    assert boundary.health.snapshot()["active"] == 0


def test_backend_loss_fails_closed_and_releases_slot(tmp_path):
    boundary = limited(tmp_path)
    (tmp_path / "limits.db").rename(tmp_path / "preserved.db")
    with pytest.raises(Failure) as caught:
        boundary.call("agent", "actor", lambda: pytest.fail("dispatched"))
    assert caught.value.status == 503
    assert boundary.health.snapshot()["active"] == 0
    assert boundary.recorder.snapshot()[-1]["status"] == 503


def test_nested_work_correlates_without_cross_request_bleed():
    boundary = Boundary("demo")

    def nested():
        return boundary.call("workflow", "worker", lambda: 1)

    assert boundary.call("agent", "worker", nested) == 1
    assert boundary.call("harness", "other", lambda: 2) == 2
    child, parent, other = boundary.recorder.snapshot()
    assert child["trace_id"] == parent["trace_id"] != other["trace_id"]
    assert child["request_id"] != parent["request_id"]


def test_quota_tenant_isolation_and_weighted_rejection(tmp_path):
    tmp_path.chmod(0o700)
    quota = Quota(
        tmp_path / "q.db", {"tenant": 5, "service": 8, "actor": 2}, window_seconds=86400
    )
    first = Boundary("blue", quota=quota)
    second = Boundary("green", quota=quota)
    assert first.call("connect", "same", lambda: 1, cost=2) == 1
    with pytest.raises(Failure) as caught:
        first.call("connect", "same", lambda: pytest.fail("ran"))
    assert caught.value.status == 429 and caught.value.error["retryable"]
    assert second.call("connect", "same", lambda: 2, cost=2) == 2


def test_dependency_and_unknown_components():
    boundary = Boundary("demo")
    boundary.health.dependency("db", False)
    with pytest.raises(Failure):
        boundary.call("agent", "actor", lambda: pytest.fail("ran"))
    boundary.health.dependency("db", True)
    with pytest.raises(ValueError):
        boundary.call("not-valid", "actor", lambda: pytest.fail("ran"))


def test_http_telemetry_correlates_nested_work(tmp_path):
    boundary = Boundary("demo")
    listener, tokens = serve(tmp_path / "studio.db")
    underlying = listener.studio.request
    listener.studio.request = lambda role, body: boundary.call(
        "agent", "worker", lambda: underlying(role, body)
    )
    with listening(listener, boundary) as port:
        status, headers, _ = send(port, tokens["editor"])
        assert status == 200
    child, parent = boundary.recorder.snapshot()
    assert headers["X-Trace-ID"] == parent["trace_id"] == child["trace_id"]


def test_nested_tenants_have_separate_traces_and_recorders():
    outer, inner = Boundary("tenant1"), Boundary("tenant2")

    def cross_domain():
        inner.call("agent", "worker", lambda: 1)
        outer.call("workflow", "worker", lambda: 2)

    outer.call("bot", "worker", cross_domain)
    child, parent = outer.recorder.snapshot()
    assert child["trace_id"] == parent["trace_id"]
    assert inner.recorder.snapshot()[0]["trace_id"] != parent["trace_id"]
    with pytest.raises(ValueError, match="tenant mismatch"):
        Boundary("tenant2", recorder=outer.recorder)
    unbound = Recorder()
    unbound.record(parent)
    with pytest.raises(ValueError, match="tenant mismatch"):
        Boundary("tenant1", recorder=unbound)
