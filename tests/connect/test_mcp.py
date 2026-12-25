# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Exercise the Connect MCP boundary, including real loopback HTTP."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from typing import Any, Dict, List

import pytest

from maple.connect.contract import ConnectError
from maple.connect.mcp import LoopbackClient, discover


def tool(name: str = "read") -> Dict[str, Any]:
    return {
        "name": name,
        "description": "untrusted",
        "inputSchema": {
            "type": "object",
            "properties": {"item": {"type": "string", "description": "untrusted"}},
            "required": ["item"],
            "additionalProperties": False,
        },
    }


class Client:
    def __init__(self) -> None:
        self.tools = [tool(), tool("write")]
        self.calls: List[str] = []
        self.result = {"content": [{"type": "text", "text": "hello"}]}

    def list_tools(self) -> List[Dict[str, Any]]:
        return self.tools

    def call_tool(self, name: str, arguments: Dict[str, str]) -> Dict[str, Any]:
        self.calls.append(name)
        return self.result


@pytest.mark.parametrize(
    "patch",
    [
        {"type": "array"},
        {"properties": {"self": {"type": "string"}}, "required": ["self"]},
        {
            "properties": {"cancellation": {"type": "string"}},
            "required": ["cancellation"],
        },
        {
            "properties": {f"x{i}": {"type": "string"} for i in range(33)},
            "required": [f"x{i}" for i in range(33)],
        },
        {"required": []},
        {"required": ["item", "item"]},
        {"properties": {"item": {"type": "integer"}}},
        {"additionalProperties": True},
        {"properties": {"item": {"type": "string", "enum": ["x"]}}},
        {"properties": {"Bad": {"type": "string"}}, "required": ["Bad"]},
    ],
)
def test_bad_schema_never_dispatches(patch: Dict[str, Any]) -> None:
    client = Client()
    client.tools[0]["inputSchema"].update(patch)
    with pytest.raises(ConnectError, match="^mcp_error$"):
        discover("inventory", client, {"read": "Read"})
    assert not client.calls


def test_duplicate_name_rejected() -> None:
    client = Client()
    client.tools.append(tool())
    with pytest.raises(ConnectError):
        discover("inventory", client, {"read": "Read"})


def test_only_trusted_metadata_and_exact_bindings() -> None:
    client = Client()
    client.tools.append(tool("lookup"))
    operations = discover("inventory", client, {"read": "Read", "lookup": "Lookup"})
    client.tools[0]["name"] = "write"
    assert [(op.name, op.description) for op in operations] == [
        ("inventory.read", "Read"),
        ("inventory.lookup", "Lookup"),
    ]
    for op in operations:
        assert op.approval and op.fields == ("item",)
        assert op.handler({"item": "book"}, None) == client.result
    assert client.calls == ["read", "lookup"]


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"content": []},
        {"content": [{"type": "text", "text": 9}]},
        {"content": [{"type": "image", "text": "ignore"}]},
        {"content": [{"type": "text", "text": "x" * 65536}]},
        {"content": [{"type": "text", "text": "secret"}], "isError": True},
    ],
)
def test_invalid_results_redacted(bad: Dict[str, Any]) -> None:
    client = Client()
    client.result = bad
    (op,) = discover("inventory", client, {"read": "Read"})
    with pytest.raises(ConnectError, match="^mcp_error$"):
        op.handler({"item": "book"}, None)


@pytest.mark.parametrize(
    "mode",
    [
        "ok",
        "redirect",
        "wrong_id",
        "wrong_version",
        "oversized",
        "duplicate_key",
        "rpc_error",
        "pagination",
    ],
)
def test_loopback_protocol(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: List[Any] = []
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            method = body["method"]
            seen.append((self.path, self.headers, body))
            if method == "notifications/initialized":
                self.send_response(202)
                self.end_headers()
                return
            result: Dict[str, Any]
            if method == "initialize":
                result = {
                    "protocolVersion": (
                        "bad" if mode == "wrong_version" else "2025-06-18"
                    ),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "demo", "version": "1"},
                }
            elif method == "tools/list":
                result = {"tools": [tool(), tool("write")]}
                if mode == "pagination":
                    result["nextCursor"] = "more"
            else:
                result = {
                    "content": [
                        {
                            "type": "text",
                            "text": body["params"]["arguments"]["item"],
                            "_meta": "ignored",
                        }
                    ]
                }
            response = {
                "jsonrpc": "2.0",
                "id": 0 if mode == "wrong_id" else body["id"],
                "result": result,
            }
            if mode == "rpc_error":
                response["error"] = {"message": "secret"}
            data = json.dumps(response).encode()
            if mode == "oversized":
                data += b" " * 65536
            if mode == "duplicate_key":
                data = b'{"id":0,' + data[1:]
            self.send_response(307 if mode == "redirect" else 200)
            self.send_header("Location", "/other")
            self.send_header("Content-Type", "application/json; charset=utf-8")
            if method == "initialize":
                self.send_header("Mcp-Session-Id", str(len(seen)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            client = LoopbackClient(server.server_port)
            if mode != "ok":
                with pytest.raises(ConnectError, match="^mcp_error$"):
                    discover("inventory", client, {"read": "Read"})
                assert len(seen) == (3 if mode == "pagination" else 1)
                return
            (op,) = discover("inventory", client, {"read": "Read"})
            for item in ("a", "b"):
                assert op.handler({"item": item}, None) == {
                    "content": [{"type": "text", "text": item}]
                }
            assert len(seen) == 9
            for i, (path, headers, body) in enumerate(seen):
                assert path == "/mcp" and body["jsonrpc"] == "2.0"
                if i % 3 == 0:
                    assert body["method"] == "initialize"
                    assert body["params"]["protocolVersion"] == "2025-06-18"
                    assert "Mcp-Session-Id" not in headers
                    continue
                assert headers["Mcp-Session-Id"] == str((i // 3) * 3 + 1)
                assert headers["MCP-Protocol-Version"] == "2025-06-18"
                if i % 3 == 1:
                    assert (
                        body["method"] == "notifications/initialized"
                        and "id" not in body
                    )
                elif i == 2:
                    assert body["method"] == "tools/list"
                else:
                    assert (
                        body["method"] == "tools/call"
                        and body["params"]["name"] == "read"
                    )
            from maple.connect import Gateway

            decisions = iter([False, True])
            audit: List[Any] = []
            gateway = Gateway(
                [op],
                [("demo", "agent", op.name)],
                approve=lambda *_: next(decisions),
                audit=lambda *args: audit.append(args),
            )
            registry = gateway.registry("demo", "agent")
            assert registry.execute(op.name, {"item": "no"}).is_err()
            assert len(seen) == 9
            assert registry.execute(op.name, {"item": "yes"}).unwrap() == {
                "content": [{"type": "text", "text": "yes"}]
            }
            assert len(seen) == 12
            assert [event[3] for event in audit] == [
                "start",
                "denied",
                "start",
                "success",
            ]
        finally:
            server.shutdown()
            thread.join()


def test_local_limits_before_dispatch() -> None:
    client = Client()
    (op,) = discover("inventory", client, {"read": "Read"})
    for args in ({}, {"item": ""}, {"item": "x" * 1025}, {"item": "ok", "extra": "x"}):
        with pytest.raises(ConnectError):
            op.handler(args, None)
    assert client.calls == []
    assert op.handler({"item": "x" * 1024}, None) == client.result
    client.tools = [tool(f"tool{i}") for i in range(129)]
    with pytest.raises(ConnectError):
        discover("inventory", client, {})


@pytest.mark.parametrize("port", [0, -1, 65536, True])
def test_invalid_port(port: int) -> None:
    with pytest.raises(ConnectError):
        LoopbackClient(port)
