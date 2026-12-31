# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Local effects for synthetic procurement. No caller-supplied paths or ports."""

from __future__ import annotations

import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic
from typing import Any

from maple.connect.gateway import Gateway
from maple.connect.mcp import LoopbackClient, discover
from maple.core.message import Message

from ._mission_worker import QUOTES, analyze

_WORKER = str(Path(__file__).resolve().with_name("_mission_worker.py"))


def delegate(
    names: list[str],
    dataset: str,
    cost: int,
    days: int,
    quotes: dict[str, list[int]] | None = None,
) -> dict[str, tuple[int, str, str]]:
    """Start every child before joining any. Reap the entire group on failure."""
    if (
        not 1 <= len(names) <= 3
        or len(set(names)) != len(names)
        or any(name not in QUOTES for name in names)
    ):
        raise ValueError("Invalid work group")
    quotes = quotes or {}
    requests = {
        name: Message(
            "CHECK_QUOTE",
            sender="supervisor",
            receiver=name,
            payload={
                "dataset": dataset,
                "cost": cost,
                "days": days,
                "quote": quotes.get(name),
            },
        )
        for name in names
    }
    jobs: dict[str, subprocess.Popen[bytes]] = {}
    results = {}
    deadline = monotonic() + 5
    with TemporaryDirectory(prefix="maple-quotes-") as directory:
        try:
            for name in names:
                jobs[name] = subprocess.Popen(
                    [sys.executable, "-I", "-S", _WORKER],
                    cwd=directory,
                    env={"LC_ALL": "C", "TMPDIR": directory},
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                )
            for name, child in jobs.items():
                data = requests[name].to_json().encode()
                if len(data) > 1024 or child.stdin is None:
                    raise ValueError("Invalid analyst input")
                child.stdin.write(data)
                child.stdin.close()
            for name, child in jobs.items():
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(_WORKER, 5)
                child.wait(timeout=remaining)
                # The fixed worker emits a single line smaller than the pipe buffer.
                if child.returncode or child.stdout is None:
                    raise RuntimeError("Analyst failed")
                response = json.loads(child.stdout.read(1024))
                correlation = str(requests[name].message_id)
                if response != {
                    "sender": name,
                    "receiver": "supervisor",
                    "correlationId": correlation,
                    "result": analyze(name, dataset, cost, days, quotes.get(name)),
                }:
                    raise ValueError("Invalid analyst result")
                results[name] = (child.pid, correlation, response["result"])
        finally:
            for child in jobs.values():
                if child.poll() is None:
                    child.kill()
                child.wait()
                if child.stdout:
                    child.stdout.close()
                if child.stdin and not child.stdin.closed:
                    child.stdin.close()
    return results


_TOOL = "archive.quote"
_ARGS = {"supplier": "Beacon"}
_VERSION = "2025-06-18"


def _reply(body: dict[str, Any]) -> dict[str, Any]:
    method = body["method"]
    if method == "initialize":
        return {
            "protocolVersion": _VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "synthetic-archive", "version": "1"},
        }
    if method == "tools/list":
        schema = {
            "type": "object",
            "properties": {"supplier": {"type": "string"}},
            "required": ["supplier"],
            "additionalProperties": False,
        }
        return {"tools": [{"name": "quote", "inputSchema": schema}]}
    if method == "tools/call" and body["params"] == {
        "name": "quote",
        "arguments": _ARGS,
    }:
        return {"content": [{"type": "text", "text": "Beacon | USD 850 | 9 days"}]}
    raise ValueError("Unsupported request")


class _Archive(BaseHTTPRequestHandler):
    timeout = 1

    def log_message(self, format: str, *args: Any) -> None:
        # Never log untrusted HTTP lines. Gateway owns the audit trail.
        return

    def do_POST(self) -> None:
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if (
                self.path != "/mcp"
                or not 0 < size <= 1024
                or self.headers.get("Origin")
            ):
                raise ValueError("Invalid envelope")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or body["jsonrpc"] != "2.0":
                raise ValueError("Invalid RPC")
            if body["method"] == "notifications/initialized":
                self.send_response(202)
                self.end_headers()
                return
            if type(body["id"]) is not int:
                raise ValueError("Invalid request ID")
            data = json.dumps(
                {"jsonrpc": "2.0", "id": body["id"], "result": _reply(body)}
            ).encode()
        except (ValueError, KeyError, TypeError, RecursionError):
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def recover() -> tuple[str, str]:
    """A one-call grant for the fixed, public synthetic archive only."""
    grant = ("lab", "supervisor", _TOOL)
    audit: list[tuple[str, ...]] = []
    with HTTPServer(("127.0.0.1", 0), _Archive) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            ops = discover(
                "archive",
                LoopbackClient(server.server_port),
                {"quote": "Read synthetic quote"},
            )
            gateway = Gateway(
                ops,
                [grant],
                audit=lambda *row: audit.append(row),
                approve=lambda tenant, actor, op, args: (tenant, actor, op) == grant
                and args == _ARGS,
            )
            response = gateway.call(*grant, _ARGS.copy())
        finally:
            server.shutdown()
            thread.join()
    if response != {"content": [{"type": "text", "text": "Beacon | USD 850 | 9 days"}]}:
        raise ValueError("Invalid archive result")
    if [row[3] for row in audit] != ["start", "success"] or audit[0][4] != audit[1][4]:
        raise RuntimeError("Missing tool audit")
    return response["content"][0]["text"], audit[1][4]
