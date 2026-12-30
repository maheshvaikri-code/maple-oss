"""Private, one-question AG-UI 1.0 subset for the offline workspace (ADR 259)."""

import json
import re
import unicodedata
from collections.abc import Iterator
from typing import Any

from maple.autonomy.retrieval import Document, InMemoryLexicalRetriever, SourceRef

_OPTIONAL = {
    "context": [],
    "tools": [],
    "state": {},
    "forwardedProps": {},
    "protocolVersion": "1.0",
}
_FIELDS = {"threadId", "runId", "messages"} | _OPTIONAL.keys()


def _identifier(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("Invalid identifier")
    return value


def _question(value: object) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 500:
        raise ValueError("Invalid question length")
    if any(unicodedata.category(char) in ("Cc", "Cs") for char in value):
        raise ValueError("Invalid question character")
    return value.strip()


def parse(body: dict[str, Any]) -> tuple[str, str, str]:
    """Return thread, run and trimmed question or raise ValueError before streaming."""
    if not isinstance(body, dict) or body.keys() - _FIELDS:
        raise ValueError("Unsupported run input")
    if any(body.get(key, default) != default for key, default in _OPTIONAL.items()):
        raise ValueError("Unsupported run option")
    messages = body.get("messages")
    if not isinstance(messages, list) or len(messages) != 1:
        raise ValueError("Expected one message")
    message = messages[0]
    if (
        not isinstance(message, dict)
        or message.keys() != {"id", "role", "content"}
        or message["role"] != "user"
    ):
        raise ValueError("Expected a user message")
    _identifier(message["id"])
    return (
        _identifier(body.get("threadId")),
        _identifier(body.get("runId")),
        _question(message["content"]),
    )


def _handbook() -> InMemoryLexicalRetriever:
    index = InMemoryLexicalRetriever()
    articles = (
        (
            "Sign-in recovery",
            "sign signin login password reset recovery locked",
            "Select Forgot password on the sign-in page. "
            "Follow the link in your email to set a new password.",
        ),
        (
            "Returns policy",
            "return returns refund refunds",
            "You can return unused items within 30 days of delivery. "
            "Open your order and select Start a return.",
        ),
        (
            "Order tracking",
            "order orders track tracking shipment shipping package parcel",
            "Open your shipping confirmation email and follow the tracking link "
            "to see the latest delivery estimate.",
        ),
    )
    for title, topics, reply in articles:
        slug = title.lower().replace(" ", "-")
        source = SourceRef(f"handbook:{slug}", title)
        index.add_document(Document(slug, f"{topics}\n{reply}", source)).unwrap()
    return index


_INDEX = _handbook()


def answer(question: str) -> tuple[str, str]:
    """Extract a reply and its citation, or return an uncited miss."""
    hits = _INDEX.search(_question(question)).unwrap()
    for hit in hits:
        topics, _, reply = hit.chunk.text.partition("\n")
        # Shared prose like "in" or "the" is insufficient evidence for a reply.
        if set(hit.matched_terms).intersection(topics.split()):
            return reply, hit.chunk.source.title or hit.chunk.source.uri
    return "No matching article in the support handbook.", ""


def _frame(kind: str, **fields: str) -> bytes:
    data = json.dumps({"type": kind, **fields}, separators=(",", ":"))
    return f"data: {data}\n\n".encode("utf-8")


def events(item: dict[str, Any]) -> Iterator[bytes]:
    """Stream only the stored answer as AG-UI HTTP SSE frames (ADR 259)."""
    ids = {
        "threadId": _identifier(item.get("threadId")),
        "runId": _identifier(item.get("runId")),
    }
    draft = item.get("draft")
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("Missing reply")
    message = "assistant:" + ids["runId"]
    yield _frame("RUN_STARTED", **ids, protocolVersion="1.0")
    yield _frame("TEXT_MESSAGE_START", messageId=message, role="assistant")
    width = 48
    for offset in range(0, len(draft), width):
        yield _frame(
            "TEXT_MESSAGE_CONTENT",
            messageId=message,
            delta=draft[offset : offset + width],
        )
    yield _frame("TEXT_MESSAGE_END", messageId=message)
    yield _frame("RUN_FINISHED", **ids)
