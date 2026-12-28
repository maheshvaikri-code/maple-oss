# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Scoped retrieval uses only the current reader's authorized snapshot."""

from __future__ import annotations

from typing import Any

import pytest

from maple.autonomy._scoped_search import search
from maple.autonomy.retrieval import Document, InMemoryLexicalRetriever


class Snapshot:
    def __init__(self, rows: list[tuple[str, str]]) -> None:
        self.rows = rows
        self.calls: list[tuple[str, int]] = []

    def visible(self, actor: str, now_ms: int) -> list[tuple[str, str]]:
        self.calls.append((actor, now_ms))
        return self.rows


@pytest.mark.parametrize(
    "override",
    [
        {"actor": ""},
        {"actor": True},
        {"actor": "a" * 65},
        {"actor": "a\n"},
        {"actor": "λ"},
        {"now_ms": True},
        {"now_ms": -1},
        {"now_ms": 2**63},
        {"now_ms": 1.0},
        {"query": None},
        {"query": "  "},
        {"query": "\ud800"},
        {"query": "é" * 512 + "x"},
        {"top_k": False},
        {"top_k": 0},
        {"top_k": 21},
        {"top_k": 2.0},
    ],
)
def test_invalid_search_does_not_advance_storage_clock(
    override: dict[str, Any],
) -> None:
    corpus = Snapshot([])
    args: dict[str, Any] = dict(actor="a", query="needle", now_ms=1)
    with pytest.raises(ValueError):
        search(corpus, **{**args, **override})
    assert corpus.calls == []


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [("k", "needle"), ("k", "secret")],
        [("k", "needle"), ("other", "\ud800")],
        [("k", "needle"), ("other", "x" * 8193)],
        [("k", "needle"), ("other", "é" * 4097)],
        [("k", "needle"), ("other", " ")],
        [("k", "needle"), ("../file", "text")],
        [("k", "needle"), ("other", None)],
        [("k", "needle"), ("other",)],
        [(str(i), "needle") for i in range(257)],
    ],
)
def test_invalid_snapshot_never_returns_partial_hits(bad: Any) -> None:
    with pytest.raises(ValueError) as exc:
        search(Snapshot(bad), "a", "needle", 0)
    assert "secret" not in str(exc.value)


def test_authorization_errors_are_redacted() -> None:
    class Denied:
        def visible(self, actor: str, now_ms: int) -> list[tuple[str, str]]:
            raise ValueError("private storage details")

    with pytest.raises(ValueError) as exc:
        search(Denied(), "a", "needle", 0)
    assert "private" not in str(exc.value)


def test_filter_before_index_and_recheck_every_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corpus = Snapshot([("key", "needle first")])
    added = []
    add = InMemoryLexicalRetriever.add_document

    def track(index: InMemoryLexicalRetriever, doc: Document) -> Any:
        assert corpus.calls
        added.append(doc.text)
        return add(index, doc)

    monkeypatch.setattr(InMemoryLexicalRetriever, "add_document", track)
    (hit,) = search(corpus, "first", "needle", 1)
    assert hit.chunk.source.uri == hit.chunk.document_id == "key"
    assert hit.chunk.text == "needle first"
    corpus.rows = []
    assert not search(corpus, "second", "needle", 2)
    assert not search(corpus, "first", "needle", 3)
    corpus.rows = [("key", "needle replacement")]
    assert search(corpus, "second", "needle", 4)[0].chunk.text == "needle replacement"
    assert corpus.calls == [("first", 1), ("second", 2), ("first", 3), ("second", 4)]
    assert added == ["needle first", "needle replacement"]


def test_rank_and_truncate_only_visible_rows() -> None:
    corpus = Snapshot([("a", "needle haystack"), ("b", "needle")])
    (best,) = search(corpus, "a", "NEEDLE", 0, top_k=1)
    assert best.chunk.document_id == "b"
    assert not search(corpus, "a", "unrelated", 0)


def test_maximum_scope_and_exact_term_crossing_default_chunk_boundary() -> None:
    term = "é" * 512
    text = ("a " * 550) + term
    text += " " * (8192 - len(text.encode()))
    corpus = Snapshot([(str(i).zfill(64), text) for i in range(256)])
    hits = search(corpus, "a" * 64, term, 2**63 - 1, top_k=20)
    assert len({hit.chunk.document_id for hit in hits}) == 20
    assert all(hit.matched_terms == (term,) for hit in hits)
    assert len(search(corpus, "a", term, 2**63 - 1)) == 5
