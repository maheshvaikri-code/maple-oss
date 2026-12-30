"""Private synthetic handbook sessions. Only fixed article IDs survive a turn."""

import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from tools._workspace_agui import _INDEX, _identifier, _question, answer
from tools._workspace_answer import _FOLLOWUP, _OPERATION
from tools._workspace_state import _MAX_THREADS
from tools._workspace_store import Store

_SCHEMA = "routes-v1"
_TENANTS = ("red", "blue")
# Specialist ID -> fixed lookup term and required citation.
_ARTICLES = {
    "returns-policy": ("refund", "Returns policy"),
    "order-tracking": ("tracking", "Order tracking"),
    "sign-in-recovery": ("password", "Sign-in recovery"),
}


@dataclass(frozen=True)
class Trace:
    specialist: str
    operation: str
    reason: str
    fresh: bool


@dataclass(frozen=True)
class Reply:
    answer: str
    source: str
    trace: Trace


def _scope(tenant: str, thread: str) -> str:
    if tenant not in _TENANTS:
        raise ValueError("unknown synthetic tenant")
    return f"{tenant}:{_identifier(thread)}"


def _load(store: Store) -> dict[str, str]:
    if not os.listdir(store.fd):
        return {}
    state = store.load()
    if state.keys() != {_SCHEMA}:
        raise ValueError("expected a routing snapshot")
    topics = state[_SCHEMA]
    if not isinstance(topics, dict) or len(topics) > len(_TENANTS) * _MAX_THREADS:
        raise ValueError("invalid routing snapshot")
    for key, article in topics.items():
        tenant, _, thread = key.partition(":")
        if (
            _scope(tenant, thread) != key
            or not isinstance(article, str)
            or article not in _ARTICLES
        ):
            raise ValueError("invalid saved topic")
    for tenant in _TENANTS:
        if sum(k.startswith(f"{tenant}:") for k in topics) > _MAX_THREADS:
            raise ValueError("invalid saved topic count")
    return topics


def _select(question: str, previous: str) -> tuple[str, str]:
    if question.startswith("/"):
        return "", "unsupported"
    if _FOLLOWUP.fullmatch(question):
        return (previous, "recalled") if previous else ("", "no-context")
    matches = set()
    generic_order = False
    for hit in _INDEX.search(question).unwrap():
        topics, _, _ = hit.chunk.text.partition("\n")
        words = set(hit.matched_terms).intersection(topics.split())
        if not words or hit.chunk.document_id not in _ARTICLES:
            continue
        # In "return my order", order is the object, not a second request.
        if words <= {"order", "orders"}:
            generic_order = True
        else:
            matches.add(hit.chunk.document_id)
    if len(matches) > 1:
        return "", "ambiguous"
    if matches:
        return matches.pop(), "matched"
    if generic_order:
        return "order-tracking", "matched"
    return "", "unmatched"


def route(
    directory: Path, tenant: str, thread: str, question: str, *, fresh: bool = False
) -> Reply:
    """Perform one offline turn under a nonblocking exclusive directory lock."""
    key = _scope(tenant, thread)
    question = _question(question)
    with closing(Store(directory)) as store:
        topics = _load(store)
        specialist, reason = _select(question, "" if fresh else topics.get(key, ""))
        if specialist:
            term, expected = _ARTICLES[specialist]
            text, source = answer(term)
            if source != expected:
                raise OSError("handbook unavailable")
            if (
                key not in topics
                and sum(k.startswith(f"{tenant}:") for k in topics) >= _MAX_THREADS
            ):
                raise OverflowError("too many active topics")
            topics[key] = specialist
            operation = _OPERATION
        else:
            topics.pop(key, None)
            text = "Ask about one topic: sign-in recovery, returns or order tracking."
            source, operation = "", "none"
        store.check()
        store.save({_SCHEMA: topics})
        return Reply(text, source, Trace(specialist, operation, reason, fresh))
