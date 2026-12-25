"""Local lexical search over operator-selected files in trusted directories."""

from __future__ import annotations

import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from maple.autonomy.retrieval import (
    ChunkingPolicy,
    Document,
    InMemoryLexicalRetriever,
    SourceRef,
    TextChunker,
)

MAX_QUESTION_CHARS = 512
_MAX_SOURCES = 16
_MAX_BYTES = 64 * 1024
_WINDOW_CHARS = 1200
# Even the longest searchable word must fit intact in at least one window.
_STEP = _WINDOW_CHARS - MAX_QUESTION_CHARS
_MAX_WINDOWS = _MAX_SOURCES * ((_MAX_BYTES + _STEP - 1) // _STEP)
_DEMO = "Returns policy: You can return unused items within 30 days."
_STOP_WORDS = {"a", "an", "the", "is", "are", "what"}
_WORD = re.compile(r"\b\w+\b")


class BotError(ValueError):
    """Safe operator-facing error without file content or raw paths."""


def _read(path: Path) -> str:
    if (
        "\x00" in str(path)
        or not path.name.isprintable()
        or path.name.startswith(".")
        or path.suffix.lower() not in {".md", ".txt"}
    ):
        raise BotError("Choose visible .md or .txt files with printable names.")
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise BotError("Choose regular files, excluding symbolic links.")
        with path.open("rb") as stream:
            data = stream.read(_MAX_BYTES + 1)
    except (OSError, UnicodeError) as exc:
        raise BotError(
            "Cannot read a selected file. Check paths and permissions."
        ) from exc
    if len(data) > _MAX_BYTES:
        raise BotError("Each file must be at most 64 KiB.")
    try:
        text = data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError as exc:
        raise BotError("Choose UTF-8 text files.") from exc
    if not text.strip() or not text.replace("\n", "").replace("\t", "").isprintable():
        raise BotError("Choose nonempty text without control characters.")
    return text


@dataclass(frozen=True)
class Bot:
    """Read-only snapshot of the selected files, with no transcript."""

    sources: tuple[str, ...]
    _texts: dict[str, str]
    _index: InMemoryLexicalRetriever

    @classmethod
    def load(cls, paths: list[Path]) -> Bot:
        """Index a whole batch of stable local files, or the demo for an empty list."""
        if len(paths) > _MAX_SOURCES:
            raise BotError("Choose at most 16 files.")
        if len({unicodedata.normalize("NFC", p.name).casefold() for p in paths}) != len(
            paths
        ):
            raise BotError("Choose files with distinct names.")
        texts = {path.name: _read(path) for path in paths} or {"demo.md": _DEMO}
        index = InMemoryLexicalRetriever(
            TextChunker(ChunkingPolicy(max_chars=_WINDOW_CHARS, overlap_chars=0)),
            max_documents=_MAX_WINDOWS,
            max_chunks=_MAX_WINDOWS,
            max_results=_MAX_WINDOWS,
        )
        # Advance independently of whitespace trimming so no source text is skipped.
        for source_id, (name, text) in enumerate(texts.items()):
            for offset in range(0, len(text), _STEP):
                window_end = offset + _WINDOW_CHARS
                window = text[offset:window_end]
                document = Document(
                    f"{source_id:02}:{offset:05}",
                    window,
                    SourceRef(name),
                    {"offset": offset},
                )
                if index.add_document(document).is_err():
                    raise BotError("Unable to index the selection. Try smaller files.")
                if window_end >= len(text):
                    break
        return cls(tuple(texts), texts, index)

    def ask(self, question: str) -> str | None:
        """Quote one matching chunk with a 1-based line citation, or return None."""
        if (
            len(question) > MAX_QUESTION_CHARS
            or not question.strip()
            or not question.isprintable()
        ):
            raise BotError(
                "Ask a nonblank question of at most 512 printable characters."
            )
        words = [
            word
            for word in _WORD.findall(question)
            if word.casefold() not in _STOP_WORDS
        ]
        if not words:
            return None
        terms = {word.casefold() for word in words}
        # A highly ranked partial match can precede the first complete match.
        result = self._index.search(" ".join(words), top_k=self._index.max_results)
        if result.is_err():
            raise BotError("Unable to search this selection.")
        for hit in result.unwrap():
            if terms != set(hit.matched_terms):
                continue
            chunk = hit.chunk
            text = self._texts[chunk.source.uri]
            offset = chunk.metadata["offset"]
            start = offset + chunk.start_char
            end = offset + chunk.end_char
            # A character window can split a long word into apparent tokens.
            whole = {
                m.group().casefold()
                for m in _WORD.finditer(text, start, end + 1)
                if m.end() <= end
            }
            if not terms <= whole:
                continue
            first = 1 + text.count("\n", 0, start)
            last = first + chunk.text.count("\n")
            return f"[{chunk.source.uri}:{first}-{last}]\n{chunk.text}"
        return None
