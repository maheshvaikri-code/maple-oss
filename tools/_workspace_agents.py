"""Deterministic specialists for authenticated synthetic Workspace authors.

An operator can trust one read-only inventory server on 127.0.0.1:<port>/mcp
(2025-06-18). The explicit command "/mcp book" authorizes only read(item:
string), with one ASCII word of 1–64 characters. No history or document is
sent. Expect a single plain text block naming the item, at most 1500 chars.
Connect enforces its protocol, socket timeout and response limits. No retries.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from unicodedata import category

from maple.autonomy.retrieval import Document, InMemoryLexicalRetriever, SourceRef
from maple.connect import ConnectError, Gateway, LoopbackClient, Operation, discover
from tools._workspace_agui import _question, answer
from tools._workspace_answer import _FOLLOWUP, _LOOKUPS, _OPERATION, _lookup
from tools._workspace_state import _MAX_DRAFT, _MAX_RUNS, _validate_runs

_DOCUMENT = "document.search"
_INVENTORY = "inventory.read"
_STOP = frozenset(
    (
        "a an and are can do does for from how i in is it my of on or "
        "the to what when where which who why with you"
    ).split()
)


@dataclass(frozen=True)
class _Route:
    tool: str
    query: str
    document: str = ""


@dataclass(frozen=True)
class _Evidence:
    text: str
    source: str


def _tokens(*texts: str) -> int:
    """Count lexical inputs, one unit per Unicode word or punctuation symbol."""
    total = sum(len(re.findall(r"\w+|[^\w\s]", text)) for text in texts)
    if total > 8192:
        raise OverflowError("specialist input exceeds budget")
    return total


def _discover(port: int) -> Operation:
    ops = discover(
        "inventory", LoopbackClient(port), {"read": "Read synthetic inventory"}
    )
    if len(ops) != 1 or ops[0].fields != ("item",):
        raise ConnectError("mcp_error")
    return ops[0]


def catalog(port: int | None) -> list[str]:
    """Advertise only currently discoverable operations with a pinned schema."""
    names = [_OPERATION, _DOCUMENT]
    if port is not None:
        try:
            names.append(_discover(port).name)
        except ConnectError:
            # Discovery is optional. A command always checks again and fails closed.
            return names
    return names


def _inventory(tenant: str, actor: str, item: str, port: int) -> _Evidence:
    try:
        gateway = Gateway(
            [_discover(port)],
            [(tenant, actor, _INVENTORY)],
            audit=lambda *fields: _LOOKUPS.append(fields),
            approve=lambda t, a, n, args: (t, a, n, args)
            == (tenant, actor, _INVENTORY, {"item": item}),
        )
        blocks = gateway.call(tenant, actor, _INVENTORY, {"item": item})["content"]
    except ConnectError:
        raise OSError("inventory unavailable") from None
    if len(blocks) != 1:
        raise OSError("invalid inventory response")
    return _Evidence(blocks[0]["text"].strip(), _INVENTORY)


def _route(
    question: str, history: list[dict[str, str]], document: str, port: int | None
) -> _Route:
    if question == "/mcp" or question.startswith("/mcp "):
        item = question[5:]
        if port is None or document or not re.fullmatch("[A-Za-z0-9_]{1,64}", item):
            raise ValueError("expected an enabled inventory item only")
        return _Route(_INVENTORY, item)
    if document:
        return _Route(_DOCUMENT, question, document)
    if _FOLLOWUP.fullmatch(question):
        for run in reversed(history):
            if run["source"] in ("", _DOCUMENT, _INVENTORY):
                break
            if not _FOLLOWUP.fullmatch(run["question"]):
                return _Route(_OPERATION, run["question"])
    return _Route(_OPERATION, question)


def _terms(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold())) - _STOP


def _research(route: _Route, tenant: str, actor: str, port: int | None) -> _Evidence:
    if route.tool == _DOCUMENT:
        index = InMemoryLexicalRetriever()
        index.add_document(
            Document("upload", route.document, SourceRef(_DOCUMENT))
        ).unwrap()
        terms = sorted(_terms(route.query))
        if terms:
            hits = index.search(" ".join(terms), top_k=1).unwrap()
            if hits:
                return _Evidence(hits[0].chunk.text, _DOCUMENT)
        return _Evidence("", "")
    if route.tool == _INVENTORY and port is not None:
        return _inventory(tenant, actor, route.query, port)
    return _Evidence(*_lookup(tenant, actor, route.query))


def _grounded(route: _Route, evidence: _Evidence) -> bool:
    text = evidence.text
    if (
        not evidence.source
        or not 0 < len(text) <= _MAX_DRAFT
        or any(c != "\n" and category(c) in ("Cc", "Cs", "Cf") for c in text)
    ):
        return False
    if route.tool == _DOCUMENT:
        return text in route.document and bool(_terms(route.query) & _terms(text))
    if route.tool == _INVENTORY:
        return route.query.casefold() in re.findall(r"\w+", text.casefold())
    return answer(route.query) == (text, evidence.source)


def execute(
    tenant: str,
    actor: str,
    question: str,
    history: list[dict[str, str]],
    document: str,
    port: int | None,
    step: Callable[[str], None],
) -> tuple[str, str, list[dict[str, Any]]]:
    """Run once using host-scoped history. Step exceptions abort before dispatch."""
    if tenant not in ("red", "blue") or actor not in ("alice", "bob"):
        raise PermissionError
    question = _question(question)
    if not isinstance(history, list) or len(history) >= _MAX_RUNS:
        raise ValueError("invalid history")
    _validate_runs(history, set())
    if (
        not isinstance(document, str)
        or len(document.encode()) > 4096
        or any(
            c not in "\n\r\t" and category(c) in ("Cc", "Cs", "Cf") for c in document
        )
    ):
        raise ValueError("invalid document")
    document = document.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")

    step("router")
    count = _tokens(
        question,
        document,
        *(r[k] for r in history for k in ("question", "draft", "source")),
    )
    route = _route(question, history, document, port)
    steps = [dict(agent="router", detail=route.tool, tokens=count, passed=True)]

    step("researcher")
    count = _tokens(route.query, route.document)
    evidence = _research(route, tenant, actor, port)
    steps.append(
        dict(
            agent="researcher",
            detail="Evidence lookup",
            tokens=count,
            passed=bool(evidence.source),
        )
    )

    step("evaluator")
    count = _tokens(route.query, route.document, evidence.text, evidence.source)
    passed = _grounded(route, evidence)
    steps.append(
        dict(agent="evaluator", detail="Grounding check", tokens=count, passed=passed)
    )
    if not passed:
        return "No matching evidence found.", "", steps
    return evidence.text, evidence.source, steps
