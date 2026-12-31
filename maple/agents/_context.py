# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local, externally synchronized context helpers. Treat retrieved text as data."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Mapping, Sequence, TypeVar

from ..autonomy.memory import EpisodicMemory
from ..autonomy.retrieval import (
    ChunkingPolicy,
    Document,
    EmbeddingProvider,
    Error,
    InMemoryLexicalRetriever,
    InMemoryVectorRetriever,
    RetrievalHit,
    RetrievalReranker,
    SourceRef,
    TextChunker,
    VectorRetrievalHit,
    rerank_hits,
)
from ..core.result import Result
from ..state.store import StateStore, StorageBackend

_T = TypeVar("_T")
_MAX_BYTES = 65536
_MAX_CHUNKS = 100
_HISTORY = 64


def _checked(result: Result[_T, Error], operation: str) -> _T:
    if not isinstance(result, Result) or result.is_err():
        raise ValueError(f"Could not complete {operation}")
    return result.unwrap()


def _text(value: str, size: int = 128) -> str:
    if (
        not isinstance(value, str)
        or len(value) > size
        or not value.strip()
        or len(value.encode()) > size
        or "\x00" in value
    ):
        raise ValueError(f"Expected nonblank text within {size} bytes")
    return value


class PromptBook:
    """In-memory templates with one-based versions and plain named fields."""

    def __init__(self) -> None:
        self._versions: dict[str, list[str]] = {}
        self._active: dict[str, int] = {}

    def save(self, name: str, template: str) -> int:
        """Validate a template and activate a new immutable revision."""
        _text(name)
        _text(template, 16384)
        if len(self._versions) >= 64 and name not in self._versions:
            raise ValueError("Prompt count exceeded")
        for _, field, spec, conversion in Formatter().parse(template):
            if field is not None and (not field.isidentifier() or spec or conversion):
                raise ValueError("Only plain named prompt fields are allowed")
        versions = self._versions.setdefault(name, [])
        if len(versions) >= 64:
            raise ValueError("Prompt revision limit exceeded")
        versions.append(template)
        self._active[name] = len(versions)
        return len(versions)

    def active(self, name: str) -> int:
        """Return the active one-based revision."""
        if _text(name) not in self._active:
            raise ValueError("Unknown prompt")
        return self._active[name]

    def history(self, name: str) -> tuple[str, ...]:
        """Return a snapshot of all templates in revision order."""
        if _text(name) not in self._versions:
            raise ValueError("Unknown prompt")
        return tuple(self._versions[name])

    def rollback(self, name: str, version: int) -> None:
        """Activate an existing revision without erasing later revisions."""
        if type(version) is not int or not 1 <= version <= len(
            self._versions.get(_text(name), [])
        ):
            raise ValueError("Unknown prompt revision")
        self._active[name] = version

    def render(self, name: str, /, **values: str) -> str:
        """Substitute an exact set of variables once, without evaluating values."""
        version = self.active(name)
        template = self._versions[name][version - 1]
        used = set()
        parts = []
        remaining = _MAX_BYTES
        for literal, field, _, _ in Formatter().parse(template):
            remaining -= len(literal.encode())
            parts.append(literal)
            if field is not None:
                used.add(field)
                value = _text(values.get(field, ""), remaining)
                remaining -= len(value.encode())
                parts.append(value)
        if len(used) != len(values) or remaining < 0:
            raise ValueError("Unexpected fields or oversized prompt")
        return "".join(parts)


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


def _check_json_depth(text: str) -> None:
    """Cap parser recursion before decoding, ignoring brackets inside strings."""
    quoted = escaped = False
    depth = 0
    for char in text:
        if escaped:
            escaped = False
        elif quoted and char == "\\":
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted and char in "[{":
            depth += 1
            if depth > 32:
                raise ValueError("JSON depth exceeded")
        elif not quoted and char in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("Unbalanced JSON")


def _validate_query(query: str, limit: int) -> None:
    _text(query, 4096)
    if type(limit) is not int or not 1 <= limit <= _MAX_CHUNKS:
        raise ValueError("Expected limit from 1 to 100")


def _document(text: str, format: str) -> str:
    _text(text, _MAX_BYTES)
    try:
        if format == "text":
            return text
        if format == "json":
            _check_json_depth(text)
            data = json.loads(text, object_pairs_hook=_unique_object)
            if not isinstance(data, (dict, list)) or not data:
                raise ValueError("Expected JSON object or array")
            return _text(
                json.dumps(data, ensure_ascii=False, allow_nan=False), _MAX_BYTES
            )
        if format == "csv":
            rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
            if (
                len(rows) < 2
                or not rows[0]
                or any(not name.strip() for name in rows[0])
                or len(set(rows[0])) != len(rows[0])
                or any(len(row) != len(rows[0]) for row in rows)
            ):
                raise ValueError("Invalid CSV table")
            return "\n".join("\t".join(row) for row in rows)
    except (ValueError, RecursionError, csv.Error) as exc:
        raise ValueError("Invalid structured document") from exc
    raise ValueError("Expected text, json or csv")


def _tags(metadata: Mapping[str, str] | None) -> dict[str, str]:
    if metadata is None:
        return {}
    if not isinstance(metadata, Mapping) or len(metadata) > 16:
        raise ValueError("Expected at most 16 metadata entries")
    return {_text(key): _text(value) for key, value in metadata.items()}


@dataclass(frozen=True)
class Hit:
    """Evidence and one-based citation in the indexed representation."""

    source: str
    text: str
    citation: str
    score: float


class Knowledge:
    """Up to 100 chunks with trusted callbacks for hybrid search and reranking."""

    def __init__(
        self,
        *,
        embedding_provider: EmbeddingProvider | None = None,
        reranker: RetrievalReranker | None = None,
    ) -> None:
        self._provider = embedding_provider
        self._reranker = reranker
        chunker = TextChunker(
            ChunkingPolicy(max_chunks=_MAX_CHUNKS, max_document_bytes=_MAX_BYTES)
        )
        self._lexical = InMemoryLexicalRetriever(chunker, max_chunks=_MAX_CHUNKS)
        self._vectors = InMemoryVectorRetriever(chunker, max_vectors=_MAX_CHUNKS)

    def _embed(self, text: str) -> Sequence[float]:
        if self._provider is None:
            raise ValueError("Missing embedding provider")
        try:
            result = self._provider.embed(text)
        except Exception as exc:
            raise ValueError("Failed embedding callback") from exc
        return _checked(result, "embedding")

    def add(
        self,
        source: str,
        text: str,
        *,
        format: str = "text",
        metadata: Mapping[str, str] | None = None,
    ) -> None:
        """Index a unique source from inline data only."""
        # A trailing whitespace-only suffix must not create another overlapping
        # window after the last nonblank character. Keep leading offsets intact.
        doc = Document(
            _text(source),
            _document(text, format).rstrip(),
            SourceRef(source),
            _tags(metadata),
        )
        chunks = _checked(self._lexical.add_document(doc), "document ingestion")
        if self._provider is not None:
            try:
                vectors = [self._embed(chunk.text) for chunk in chunks]
                _checked(self._vectors.add_document(doc, vectors), "vector ingestion")
            except ValueError:
                _checked(self._lexical.remove_document(source), "ingestion rollback")
                raise

    def search(
        self, query: str, limit: int = 3, *, metadata: Mapping[str, str] | None = None
    ) -> tuple[Hit, ...]:
        """Filter before reciprocal rank fusion, optional reranking and final limit."""
        _validate_query(query, limit)
        tags = _tags(metadata)
        rankings: list[Sequence[RetrievalHit | VectorRetrievalHit]] = [
            _checked(self._lexical.search(query, top_k=_MAX_CHUNKS), "lexical search")
        ]
        if self._provider is not None:
            rankings.append(
                _checked(
                    self._vectors.search(
                        self._embed(query), top_k=_MAX_CHUNKS, min_score=1e-9
                    ),
                    "vector search",
                )
            )
        fused: dict[str, RetrievalHit] = {}
        for ranking in rankings:
            rank = 0
            for hit in ranking:
                chunk = hit.chunk
                if not tags.items() <= chunk.metadata.items():
                    continue
                rank += 1
                previous = fused.get(chunk.chunk_id)
                score = (previous.score if previous else 0.0) + 1 / (60 + rank)
                fused[chunk.chunk_id] = RetrievalHit(chunk, score, ())
        candidates = sorted(fused.values(), key=lambda h: (-h.score, h.chunk.chunk_id))
        if self._reranker is not None:
            ranked = _checked(
                rerank_hits(query, candidates, self._reranker, top_k=limit), "reranking"
            )
            candidates = [RetrievalHit(h.chunk, h.score, ()) for h in ranked]
        return tuple(
            Hit(
                h.chunk.source.uri,
                h.chunk.text,
                f"{h.chunk.source.uri}#{h.chunk.index+1}",
                h.score,
            )
            for h in candidates[:limit]
        )


class Memory:
    """Single-writer history on a trusted SQLite path in a private directory.

    The host must protect the directory and all parent paths against untrusted
    writers, restrict database access, and authorize tenant and session IDs.
    Stored text is unencrypted. Recall re-embeds retained entries
    with the supplied trusted provider, or uses lexical search alone.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        tenant: str,
        session: str,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        scope = json.dumps([_text(tenant), _text(session)]).encode()
        self._key = "agents:" + hashlib.sha256(scope).hexdigest()
        self._provider = embedding_provider
        if not isinstance(path, (str, Path)) or not str(path).strip():
            raise ValueError("Expected a trusted database path")
        database = Path(path).absolute()
        if database.is_symlink() or (database.exists() and not database.is_file()):
            raise ValueError("Expected a regular database file")
        try:
            if not database.exists():
                # SQLite otherwise creates the history file using the host umask.
                os.close(os.open(database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            store = StateStore(
                StorageBackend.DATABASE,
                config={"database_path": str(database)},
            )
        except (OSError, sqlite3.Error) as exc:
            raise ValueError("Memory database unavailable") from exc
        self._events = EpisodicMemory(store, max_events_per_task=_HISTORY)

    def remember(self, text: str) -> None:
        """Keep the latest 64 entries of up to 1024 bytes each."""
        _checked(
            self._events.record(self._key, {"text": _text(text, 1024)}), "memory write"
        )

    def history(self) -> tuple[str, ...]:
        """Read the current scope in chronological order."""
        events = _checked(self._events.recall(self._key), "memory read")
        if len(events) > _HISTORY:
            raise ValueError("Invalid history length")
        return tuple(_text(event.get("text", ""), 1024) for event in events)

    def recall(self, query: str, limit: int = 3) -> tuple[str, ...]:
        """Rank only this scope's retained entries."""
        _validate_query(query, limit)
        kb = Knowledge(embedding_provider=self._provider)
        records = self.history()
        for index, text in enumerate(records):
            kb.add(str(index), text)
        return tuple(records[int(hit.source)] for hit in kb.search(query, limit))
