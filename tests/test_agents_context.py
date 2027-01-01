"""Offline context qualification against native retrieval and SQLite."""

import os
from pathlib import Path
from typing import Sequence
from unittest.mock import patch

import pytest

from maple.agents._context import Knowledge, Memory, PromptBook
from maple.autonomy.retrieval import DocumentChunk, Error
from maple.core.result import Result


class Concepts:
    def embed(self, text: str) -> Result[Sequence[float], Error]:
        if text == "broken":
            return Result.err({"message": "private details"})
        if "car" in text or "automobile" in text:
            return Result.ok([1.0, 0.0])
        return Result.ok([0.0, 1.0])


class PreferManual:
    def score(self, query: str, chunk: DocumentChunk) -> Result[float, Error]:
        return Result.ok(float(chunk.source.uri == "manual"))


def test_prompt_versions_exact_fields_and_literal_values() -> None:
    book = PromptBook()
    first = book.save("welcome", "Hello {who} {{literal}}")
    for invalid in ("{who.attr}", "{who[0]}", "{who!s}", "{x:100000000}", "{"):
        with pytest.raises(ValueError):
            book.save("welcome", invalid)
    with pytest.raises(ValueError):
        book.render("welcome")
    with pytest.raises(ValueError):
        book.render("welcome", who="A", extra="B")
    assert book.save("welcome", "Bye") == 2
    with pytest.raises(ValueError):
        book.rollback("welcome", 0)
    assert book.render("welcome") == "Bye"
    book.rollback("welcome", first)
    assert book.render("welcome", who="{other}") == "Hello {other} {literal}"
    assert book.save("welcome", "Again") == 3


def test_prompt_expansion_budget() -> None:
    book = PromptBook()
    book.save("x", "{v}" * 100)
    with pytest.raises(ValueError):
        book.render("x", v="x" * 1000)


@pytest.mark.parametrize(
    "fmt,text",
    [
        ("csv", "a,b\nc"),
        ("csv", 'a,b\n"oops'),
        ("json", '{"a":'),
        ("json", "[NaN]"),
        ("json", '[{"key":1,"key":2}]'),
        ("json", "[" * 2000 + "]" * 2000),
        ("text", " "),
        ("text", "x" * 65537),
        ("xml", "<a/>"),
    ],
)
def test_bad_ingestion_does_not_reserve_source(fmt: str, text: str) -> None:
    kb = Knowledge()
    with pytest.raises(ValueError):
        kb.add("doc", text, format=fmt)
    kb.add("doc", "valid")
    assert kb.search("valid")[0].text == "valid"


def test_chunking_metadata_filter_and_source_citation() -> None:
    kb = Knowledge()
    tags = {"edition": "one"}
    kb.add("notes", "background " * 180 + "limit 42", metadata=tags)
    tags["edition"] = "two"
    kb.add("policy", '{"limit": 21}', format="json", metadata=tags)
    kb.add("table", "region,limit\nUS,5", format="csv")
    assert len(kb.search("limit")) == 3
    (match,) = kb.search("limit", 1, metadata={"edition": "one"})
    assert match.source == "notes" and "42" in match.text
    assert match.citation == "notes#2"
    assert kb.search("limit", metadata=tags)[0].source == "policy"
    assert kb.search("region")[0].source == "table"
    assert kb.search("absent") == ()


def test_hybrid_rank_fusion_reranking_and_atomic_failure() -> None:
    kb = Knowledge(embedding_provider=Concepts())
    with pytest.raises(ValueError, match="embedding") as error:
        kb.add("manual", "broken")
    assert "private" not in str(error.value)
    kb.add("manual", "automobile")
    kb.add("glossary", "car")
    assert [hit.source for hit in kb.search("car")] == ["glossary", "manual"]
    ranked = Knowledge(embedding_provider=Concepts(), reranker=PreferManual())
    ranked.add("manual", "automobile")
    ranked.add("glossary", "car")
    assert ranked.search("car", 1)[0].source == "manual"


@pytest.mark.parametrize("limit", [True, 0, -1, 101])
def test_query_rejects_invalid_limits(limit: int) -> None:
    with pytest.raises(ValueError):
        Knowledge().search("query", limit)


def test_memory_restores_isolated_history_and_semantic_recall(tmp_path: Path) -> None:
    db = tmp_path / "history.db"
    first = Memory(db, tenant="a", session="bc")
    first.remember("automobile")
    first.remember("train")
    for tenant, session in [("ab", "c"), ("other", "bc"), ("a", "other")]:
        other = Memory(db, tenant=tenant, session=session)
        assert other.history() == ()
        other.remember("car")
    restored = Memory(db, tenant="a", session="bc", embedding_provider=Concepts())
    assert restored.history() == ("automobile", "train")
    assert restored.recall("car") == ("automobile",)
    assert first.recall("car") == ()


def test_memory_validates_scope_and_bounds_retention(tmp_path: Path) -> None:
    db = tmp_path / "history.db"
    with pytest.raises(ValueError):
        Memory(db, tenant="", session="bc")
    assert not db.exists()
    memory = Memory(db, tenant="a", session="bc")
    for index in range(65):
        memory.remember(str(index))
    with pytest.raises(ValueError):
        memory.remember("x" * 1025)
    assert memory.history() == tuple(map(str, range(1, 65)))


def test_json_brackets_inside_strings_do_not_increase_depth() -> None:
    kb = Knowledge()
    kb.add("doc", '["brackets' + "[" * 100 + '"]', format="json")
    assert kb.search("brackets")[0].source == "doc"


def test_memory_invalid_recall_does_not_send_history(tmp_path: Path) -> None:
    db = tmp_path / "memory.db"
    with patch.object(os, "open", wraps=os.open) as opened:
        memory = Memory(db, tenant="a", session="b", embedding_provider=Concepts())
    opened.assert_any_call(db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    assert db.is_file()
    # Windows reports DOS attributes here. Access is governed by the host ACL.
    if os.name == "posix":
        assert db.stat().st_mode & 0o077 == 0
    memory.remember("broken")
    with pytest.raises(ValueError, match="limit"):
        memory.recall("car", limit=0)
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(db)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        # An unprivileged Windows runner can lack SeCreateSymbolicLinkPrivilege.
        with patch.object(Path, "is_symlink", return_value=True), pytest.raises(
            ValueError, match="regular database file"
        ):
            Memory(alias, tenant="a", session="b")
        assert not alias.exists()
    else:
        with pytest.raises(ValueError, match="regular database file"):
            Memory(alias, tenant="a", session="b")


def test_prompt_history_snapshot_survives_rollback_and_new_save() -> None:
    book = PromptBook()
    with pytest.raises(ValueError):
        book.active("letter")
    with pytest.raises(ValueError):
        book.history("letter")
    book.save("letter", "{name}")
    book.save("letter", "Dear {name}")
    revisions = book.history("letter")
    assert book.active("letter") == 2
    book.rollback("letter", 1)
    assert book.active("letter") == 1
    assert book.render("letter", name="Ada") == "Ada"
    book.save("letter", "To {name}")
    assert book.active("letter") == 3
    assert revisions == ("{name}", "Dear {name}")
    assert book.history("letter") == revisions + ("To {name}",)


def test_terminal_whitespace_does_not_duplicate_evidence() -> None:
    kb = Knowledge()
    kb.add("note", "billing review\n")
    assert [hit.text for hit in kb.search("review")] == ["billing review"]


def test_full_memory_recalls_whole_records_after_reopen(tmp_path: Path) -> None:
    path = tmp_path / "events.db"
    memory = Memory(path, tenant="t", session="s")
    records = [f"entry{i:02} " + "abc " * 254 for i in range(64)]
    for record in records:
        assert len(record.encode()) == 1024
        memory.remember(record)
    reopened = Memory(path, tenant="t", session="s")
    assert reopened.history() == tuple(records)
    assert reopened.recall("entry63") == (records[-1],)
    assert sorted(reopened.recall("abc", limit=64)) == records


def test_exact_json_depth_boundary() -> None:
    kb = Knowledge()
    kb.add("allowed", "[" * 32 + "1" + "]" * 32, format="json")
    with pytest.raises(ValueError):
        kb.add("refused", "[" * 33 + "1" + "]" * 33, format="json")
