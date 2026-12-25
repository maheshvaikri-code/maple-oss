# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Approval-only MCP tools. The host must trust the service on the chosen port.

Only local descriptions enter the catalog. Treat all returned text as untrusted.
"""

import json
import re
from http.client import HTTPConnection, HTTPException
from typing import Any, Dict, List, Mapping, Optional, Protocol, Tuple

from .contract import ConnectError, Operation

__all__ = ["discover", "LoopbackClient"]

_VERSION = "2025-06-18"
_MAX_TOOLS = 128
_MAX_FIELDS = 32
_MAX_VALUE = 1024
_LIMIT = 64 * 1024
_TIMEOUT_SECONDS = 3
_IDENTIFIER = re.compile("[a-z][a-z0-9_]{0,63}")
_Object = Dict[str, Any]


class _Client(Protocol):
    def list_tools(self) -> List[_Object]: ...

    def call_tool(self, name: str, arguments: Dict[str, str]) -> _Object: ...


def _require(valid: bool) -> None:
    if not valid:
        raise ConnectError("mcp_error")


def _identifier(value: object) -> bool:
    return isinstance(value, str) and _IDENTIFIER.fullmatch(value) is not None


def _encode(value: object) -> bytes:
    try:
        data = json.dumps(
            value, allow_nan=False, ensure_ascii=False, separators=(",", ":")
        ).encode()
    except (ValueError, TypeError, RecursionError):
        raise ConnectError("mcp_error") from None
    _require(len(data) <= _LIMIT)
    return data


def _fields(schema: Any) -> Tuple[str, ...]:
    _require(isinstance(schema, dict) and schema.get("type") == "object")
    _require(
        schema.keys()
        <= {
            "type",
            "properties",
            "required",
            "additionalProperties",
            "description",
            "title",
            "$schema",
        }
    )
    _require(schema.get("additionalProperties", False) is False)
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    _require(isinstance(properties, dict) and len(properties) <= _MAX_FIELDS)
    _require(
        isinstance(required, list)
        and len(required) == len(properties)
        and all(_identifier(k) and k not in {"self", "cancellation"} for k in required)
    )
    _require(set(required) == properties.keys())
    for field in properties.values():
        _require(
            isinstance(field, dict)
            and field.get("type") == "string"
            and field.keys() <= {"type", "description", "title"}
        )
    return tuple(sorted(properties))


def _operation(
    namespace: str,
    client: _Client,
    name: str,
    description: str,
    fields: Tuple[str, ...],
) -> Operation:
    def invoke(arguments: Dict[str, str], credential: Optional[str]) -> _Object:
        _require(
            arguments.keys() == set(fields)
            and all(
                isinstance(v, str) and 0 < len(v) <= _MAX_VALUE
                for v in arguments.values()
            )
        )
        try:
            result = client.call_tool(name, dict(arguments))
        except Exception:
            raise ConnectError("mcp_error") from None
        _encode(result)
        _require(isinstance(result, dict) and result.get("isError", False) is False)
        content = result.get("content")
        if not isinstance(content, list) or not content:
            raise ConnectError("mcp_error")
        blocks = []
        for block in content:
            _require(
                isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
            )
            blocks.append({"type": "text", "text": block["text"]})
        return {"content": blocks}

    return Operation(f"{namespace}.{name}", description, fields, invoke, approval=True)


def discover(
    namespace: str, client: _Client, allowed: Mapping[str, str]
) -> List[Operation]:
    """Bind exact allowlisted names to trusted descriptions, or raise ConnectError.

    A host must install these operations through Gateway for grants and approval.
    """
    _require(_identifier(namespace))
    _require(
        all(
            _identifier(k) and isinstance(v, str) and bool(v.strip())
            for k, v in allowed.items()
        )
    )
    try:
        tools = client.list_tools()
    except Exception:
        raise ConnectError("mcp_error") from None
    _require(isinstance(tools, list) and len(tools) <= _MAX_TOOLS)
    _encode(tools)
    operations = []
    seen = set()
    for tool in tools:
        _require(isinstance(tool, dict))
        name = tool.get("name")
        if not isinstance(name, str) or not name:
            raise ConnectError("mcp_error")
        if name not in allowed:
            continue
        _require(name not in seen)
        seen.add(name)
        operations.append(
            _operation(
                namespace, client, name, allowed[name], _fields(tool.get("inputSchema"))
            )
        )
    return operations


def _unique_object(pairs: List[Tuple[str, Any]]) -> _Object:
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


class LoopbackClient:
    """Concurrent, one initialized HTTP session per operation, no retries.

    Only 127.0.0.1 /mcp, JSON responses up to 64 KiB and a three-second
    socket timeout. Transport and protocol failures raise ConnectError.
    """

    def __init__(self, port: int) -> None:
        _require(type(port) is int and 1 <= port <= 65535)
        self._port = port

    def _post(self, message: _Object, headers: Dict[str, str]) -> _Object:
        connection = HTTPConnection("127.0.0.1", self._port, timeout=_TIMEOUT_SECONDS)
        try:
            connection.request("POST", "/mcp", body=_encode(message), headers=headers)
            with connection.getresponse() as response:
                if "id" not in message:
                    _require(response.status == 202 and not response.read(1))
                    return {}
                _require(
                    response.status == 200
                    and response.headers.get_content_type() == "application/json"
                )
                if message["method"] == "initialize":
                    session = response.getheader("Mcp-Session-Id")
                    if session is not None:
                        _require(re.fullmatch(r"[!-~]{1,256}", session) is not None)
                        headers["Mcp-Session-Id"] = session
                data = response.read(_LIMIT + 1)
                _require(len(data) <= _LIMIT and not response.length)
                reply = json.loads(data.decode(), object_pairs_hook=_unique_object)
                _encode(reply)
        except (OSError, HTTPException, ValueError, RecursionError):
            raise ConnectError("mcp_error") from None
        finally:
            connection.close()
        _require(
            isinstance(reply, dict)
            and reply.get("jsonrpc") == "2.0"
            and type(reply.get("id")) is int
            and reply["id"] == message["id"]
            and "error" not in reply
        )
        result = reply.get("result")
        if not isinstance(result, dict):
            raise ConnectError("mcp_error")
        return result

    def _request(self, method: str, params: _Object) -> _Object:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        init = self._post(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": _VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "maple-connect", "version": "1"},
                },
            },
            headers,
        )
        capabilities = init.get("capabilities")
        _require(
            init.get("protocolVersion") == _VERSION
            and isinstance(capabilities, dict)
            and isinstance(capabilities.get("tools"), dict)
        )
        headers["MCP-Protocol-Version"] = _VERSION
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, headers)
        return self._post(
            {"jsonrpc": "2.0", "id": 2, "method": method, "params": params}, headers
        )

    def list_tools(self) -> List[_Object]:
        """Request a single complete page of tools."""
        result = self._request("tools/list", {})
        tools = result.get("tools")
        if "nextCursor" in result or not isinstance(tools, list):
            raise ConnectError("mcp_error")
        return tools

    def call_tool(self, name: str, arguments: Dict[str, str]) -> _Object:
        """Issue one raw tools/call. Host-only transport without gateway checks."""
        return self._request("tools/call", {"name": name, "arguments": arguments})
