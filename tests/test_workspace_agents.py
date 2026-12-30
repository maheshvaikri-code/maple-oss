"""Private specialist handoffs and the operator's synthetic MCP boundary."""

import json
from collections.abc import Mapping
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from tools._workspace_agents import catalog, execute


def test_denied_and_invalid_inputs_do_not_start_research() -> None:
    started: list[str] = []
    with pytest.raises(PermissionError):
        execute("red", "robin", "refund", [], "", None, started.append)
    for doc in ("é" * 2049, "bad\x00", "bad\ud800"):
        with pytest.raises(ValueError):
            execute("blue", "alice", "refund", [], doc, None, started.append)
    for question in ("/mcp book", "/mcp", "/mcp book & write"):
        with pytest.raises(ValueError):
            execute("blue", "alice", question, [], "", None, started.append)
    assert "researcher" not in started


def test_router_budget_before_dispatch() -> None:
    history = [
        dict(runId=str(i), question="?", draft="!" * 1500, source="s") for i in range(6)
    ]
    started: list[str] = []
    with pytest.raises(OverflowError):
        execute("red", "bob", "refund", history, "", None, started.append)
    assert "researcher" not in started


def test_handbook_followup_only_reuses_cited_questions() -> None:
    started: list[str] = []
    draft, source, steps = execute(
        "red", "bob", "refund?", [], "", None, started.append
    )
    assert "30 days" in draft and source == "Returns policy"
    assert (
        started == [s["agent"] for s in steps] == ["router", "researcher", "evaluator"]
    )
    assert all(s.keys() == {"agent", "detail", "tokens", "passed"} for s in steps)
    assert all(s["passed"] and 0 < s["tokens"] <= 8192 for s in steps)
    assert steps[0]["tokens"] == 2
    history = [dict(runId="a", question="refund?", draft="fake", source=source)]
    result = execute("red", "bob", "How long?", history, "", None, started.append)
    assert result[:2] == (draft, source)
    history[0]["source"] = ""
    assert not execute("red", "bob", "How long?", history, "", None, started.append)[1]


def test_document_extractive_grounding_and_isolation() -> None:
    doc = "é" * 2044 + " lantern"
    draft, source, steps = execute("blue", "alice", "lantern", [], doc, None, print)
    assert draft in doc and "lantern" in draft and source and len(draft) <= 1500
    assert all("lantern" not in s["detail"] for s in steps)
    assert steps[1]["tokens"] == 3
    for question, doc in (
        ("lantern", ""),
        ("What is the refund?", "The lantern is lit."),
    ):
        draft, source, steps = execute("blue", "alice", question, [], doc, None, print)
        assert not source and not steps[-1]["passed"] and "lantern" not in draft


def test_real_discovery_invocation_and_evaluation() -> None:
    calls = []
    schema = dict(
        type="object",
        properties={"item": {"type": "string"}},
        required=["item"],
        additionalProperties=False,
    )
    response = {"content": [{"type": "text", "text": "Book stock is 3."}]}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            method = body["method"]
            if method == "notifications/initialized":
                self.send_response(202)
                self.end_headers()
                return
            result: Mapping[str, object]
            if method == "initialize":
                result = dict(protocolVersion="2025-06-18", capabilities={"tools": {}})
            elif method == "tools/list":
                result = dict(
                    tools=[dict(name="write"), dict(name="read", inputSchema=schema)]
                )
            else:
                calls.append((self.path, method, body["params"]))
                result = response
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps(dict(jsonrpc="2.0", id=body["id"], result=result)).encode()
            )

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        port = server.server_port
        try:
            assert catalog(port) == [*catalog(None), "inventory.read"]
            assert not calls
            history = [dict(runId="a", question="secret", draft="private", source="x")]
            args = ("blue", "bob", "/mcp book", history, "", port, print)

            def interrupt(name: str) -> None:
                if name == "researcher":
                    raise RuntimeError("activity lease lost")

            with pytest.raises(RuntimeError):
                execute("blue", "bob", "/mcp book", history, "", port, interrupt)
            assert not calls
            draft, source, steps = execute(*args)
            assert source == "inventory.read" and draft == "Book stock is 3."
            assert steps[-1]["passed"]
            assert calls == [
                ("/mcp", "tools/call", dict(name="read", arguments={"item": "book"}))
            ]
            response["content"][0]["text"] = "Notebook stock is 8."
            draft, source, steps = execute(*args)
            assert not source and "8" not in draft and not steps[-1]["passed"]
            response["content"][0]["text"] = "book" + "!" * 8192
            with pytest.raises(OverflowError):
                execute(*args)
            schema.update(properties={}, required=[])
            assert catalog(port) == catalog(None)
            with pytest.raises(OSError):
                execute(*args)
            assert len(calls) == 3
        finally:
            server.shutdown()
            thread.join()
