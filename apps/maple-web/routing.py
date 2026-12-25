"""Narrow dispatch for the single-operator, connected pilot."""

import json
from dataclasses import dataclass
from http.client import HTTPConnection
from threading import BoundedSemaphore
from typing import Any

import delegation
from maple_bot.engine import Bot

from maple.durable import DurableClient

_MODEL = "qwen3:8b"
_slot = BoundedSemaphore(1)


def _chat(question: str) -> str:
    request = dict(
        model=_MODEL,
        stream=False,
        think=False,
        keep_alive=0,
        messages=[dict(role="user", content=question)],
        options=dict(temperature=0, num_ctx=2048, num_predict=128),
    )
    conn = HTTPConnection("127.0.0.1", 11434, timeout=45)
    try:
        conn.request(
            "POST",
            "/api/chat",
            json.dumps(request),
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("Model unavailable")
        raw = response.read(65537)
    finally:
        conn.close()
    if len(raw) <= 65536:
        try:
            data = json.loads(raw)
            if (
                isinstance(data, dict)
                and data.get("done") is True
                and data.get("model") == _MODEL
                and not data.get("error")
            ):
                message = data.get("message")
                if (
                    isinstance(message, dict)
                    and message.get("role") == "assistant"
                    and not message.get("tool_calls")
                ):
                    answer = message.get("content")
                    if (
                        isinstance(answer, str)
                        and answer.strip()
                        and len(answer.encode()) <= 8192
                    ):
                        return answer.strip()
        except (ValueError, RecursionError):
            pass
    raise RuntimeError("Invalid model response")


@dataclass(frozen=True)
class Router:
    bot: Bot
    ollama: bool = False
    client: DurableClient | None = None

    def __call__(self, action: str, body: dict[str, Any]) -> dict[str, Any]:
        if action in ("submit", "status"):
            if self.client is None:
                raise RuntimeError("Delegation disabled")
            operation = delegation.submit if action == "submit" else delegation.status
            return operation(self.client, body)
        if action != "ask" or set(body) != {"question", "route"}:
            raise ValueError
        q = body["question"]
        if (
            not isinstance(q, str)
            or not q.strip()
            or len(q) > 500
            or not q.isprintable()
        ):
            raise ValueError
        if body["route"] == "bot":
            return {"answer": self.bot.ask(q) or "No match in the selected documents."}
        if body["route"] != "model":
            raise ValueError
        if not self.ollama or not _slot.acquire(blocking=False):
            raise RuntimeError("Model disabled or busy")
        try:
            return {"answer": _chat(q)}
        finally:
            _slot.release()
