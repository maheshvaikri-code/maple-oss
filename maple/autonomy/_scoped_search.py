# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Rank a fresh, reader-filtered snapshot without retaining a shared index."""

from __future__ import annotations

import re
from typing import List, Protocol, Tuple

from .retrieval import (
    ChunkingPolicy,
    Document,
    InMemoryLexicalRetriever,
    RetrievalHit,
    SourceRef,
    TextChunker,
)

_ID = re.compile(r"[a-zA-Z0-9_-]{1,64}")
_MAX_TEXT_BYTES = 8192


class _Corpus(Protocol):
    def visible(self, actor: str, now_ms: int) -> List[Tuple[str, str]]:
        """Return only live documents granted to this reader."""
        ...


def _bounded_text(value: str, limit: int) -> bool:
    if type(value) is not str or len(value) > limit or not value.strip():
        return False
    try:
        return len(value.encode("utf-8")) <= limit
    except UnicodeEncodeError:
        return False


def search(
    corpus: _Corpus, actor: str, query: str, now_ms: int, *, top_k: int = 5
) -> List[RetrievalHit]:
    """The host supplies an authenticated actor, scoped corpus and trusted clock."""
    if (
        type(actor) is not str
        or not _ID.fullmatch(actor)
        or type(now_ms) is not int
        or not 0 <= now_ms < 2**63
        or type(top_k) is not int
        or not 1 <= top_k <= 20
        or not _bounded_text(query, 1024)
    ):
        raise ValueError("invalid scoped search")

    try:
        rows = corpus.visible(actor, now_ms)
    except ValueError:
        raise ValueError("scoped search unavailable") from None
    if type(rows) is not list or len(rows) > 256:
        raise ValueError("invalid scoped snapshot")

    # Keep even a maximum-size document in one hit without splitting long terms.
    policy = ChunkingPolicy(max_chars=_MAX_TEXT_BYTES, overlap_chars=0)
    index = InMemoryLexicalRetriever(TextChunker(policy))
    for row in rows:
        if type(row) is not tuple or len(row) != 2:
            raise ValueError("invalid scoped snapshot")
        key, text = row
        if (
            type(key) is not str
            or not _ID.fullmatch(key)
            or not _bounded_text(text, _MAX_TEXT_BYTES)
        ):
            raise ValueError("invalid scoped document")
        if index.add_document(Document(key, text, SourceRef(key))).is_err():
            raise ValueError("invalid scoped document")
    hits = index.search(query, top_k=top_k)
    if hits.is_err():
        raise ValueError("scoped search unavailable")
    return hits.unwrap()
