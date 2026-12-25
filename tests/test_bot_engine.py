"""Offline source validation and cited lexical lookup."""

import os
import stat
from pathlib import Path
from unittest.mock import patch as mock_patch

import pytest

with pytest.MonkeyPatch.context() as patch:
    patch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "apps/maple-bot/src")
    )
    from maple_bot.engine import Bot, BotError


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b" \n\t",
        b"\xff",
        b"x" * 65537,
        b"hi\x1b[2J",
        b"abc\rdef",
        b"abc\x00",
        "abc\u202e".encode(),
        "abc\x9b".encode(),
    ],
)
def test_invalid_batch_rejected_without_mutation(tmp_path: Path, data: bytes) -> None:
    good, bad = tmp_path / "good.md", tmp_path / "bad.txt"
    good.write_bytes(b"valid")
    bad.write_bytes(data)
    with pytest.raises(BotError):
        Bot.load([good, bad])
    assert good.read_bytes() == b"valid"
    assert bad.read_bytes() == data


@pytest.mark.parametrize(
    "name", [".private.md", "secret.pdf", "noext", "bad\x1b.txt", "bad\n.md"]
)
def test_invalid_name_rejected(tmp_path: Path, name: str) -> None:
    path = tmp_path / name
    if name.isprintable():
        path.write_bytes(b"valid")
    with pytest.raises(BotError, match="visible") as error:
        Bot.load([path])
    assert name not in str(error.value)


def test_only_regular_non_link_sources(tmp_path: Path) -> None:
    folder = tmp_path / "directory.txt"
    folder.mkdir()
    target = tmp_path / "target.txt"
    target.write_bytes(b"valid")
    link = tmp_path / "link.md"
    if os.name == "nt":
        # Creating a link on Windows can require elevated privileges.
        link.write_bytes(b"valid")
        link_stat = os.stat_result((stat.S_IFLNK,) + (0,) * 9)
        with mock_patch.object(Path, "lstat", return_value=link_stat), pytest.raises(
            BotError
        ):
            Bot.load([link])
    else:
        link.symlink_to(target)
        with pytest.raises(BotError):
            Bot.load([link])
    for path in (folder, tmp_path / "missing.txt"):
        with pytest.raises(BotError):
            Bot.load([path])


def test_count_and_name_bounds(tmp_path: Path) -> None:
    paths = [tmp_path / f"{i}.md" for i in range(17)]
    for path in paths:
        path.write_bytes(b"sample")
    assert Bot.load(paths[:16]).sources == tuple(p.name for p in paths[:16])
    with pytest.raises(BotError):
        Bot.load(paths)
    duplicate = tmp_path / "other" / "0.MD"
    duplicate.parent.mkdir()
    duplicate.write_bytes(b"sample")
    with pytest.raises(BotError):
        Bot.load([paths[0], duplicate])


@pytest.mark.parametrize("question", ["", "  ", "x" * 513, "a\n", "\x1b", "bad\u202e"])
def test_question_bounds(question: str) -> None:
    with pytest.raises(BotError):
        Bot.load([]).ask(question)


def test_demo_requires_all_significant_words() -> None:
    bot = Bot.load([])
    assert bot.sources == ("demo.md",)
    assert bot.ask("What is the returns policy?") == (
        "[demo.md:1-1]\nReturns policy: You can return unused items within 30 days."
    )
    assert bot.ask("returns".ljust(512))
    for question in ("returns overseas", "is the", "???", "ret", "returns not"):
        assert bot.ask(question) is None


def test_citation_uses_original_line_numbers_and_loaded_text(tmp_path: Path) -> None:
    path = tmp_path / "guide.md"
    path.write_bytes("\r\n\r\n  Straße\r\n\tCafé!\r\n".encode())
    bot = Bot.load([path])
    path.write_bytes(b"changed")
    assert bot.ask("STRASSE café") == "[guide.md:3-4]\nStraße\n\tCafé!"
    assert bot.ask("changed") is None


def test_chunk_locality_and_byte_limit(tmp_path: Path) -> None:
    first, second = tmp_path / "a.md", tmp_path / "b.txt"
    first.write_bytes(b"alpha " + b"x " * 32762 + b"omega!")
    second.write_bytes(b"delta")
    bot = Bot.load([first, second])
    assert bot.ask("alpha delta") is None
    assert bot.ask("alpha omega") is None
    assert bot.ask("omega")


def test_split_word_does_not_create_false_hit(tmp_path: Path) -> None:
    path = tmp_path / "long.txt"
    path.write_bytes(b"a" * 1136 + b"returns" + b"." * 64)
    assert Bot.load([path]).ask("returns") is None


def test_complete_match_after_many_partial_hits(tmp_path: Path) -> None:
    paths = [tmp_path / f"{i}.md" for i in range(10)]
    for path in paths:
        path.write_bytes(b"alpha")
    paths[-1].write_bytes(b"alpha beta " + b"data " * 100)
    answer = Bot.load(paths).ask("alpha beta")
    assert answer and answer.startswith("[9.md:1-1]")


def test_whitespace_prefix_preserves_searchable_suffix(tmp_path: Path) -> None:
    path = tmp_path / "test.md"
    path.write_bytes(b"\n" * 1000 + b"returns." + b"." * 200)
    assert Bot.load([path]).ask("returns") == "[test.md:1001-1001]\nreturns" + "." * 193


def test_long_word_crossing_window_retains_source_lines(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    word = "z" * 512
    passage = "." * 300 + word + "\nEnd"
    path.write_bytes(("\n" * 700 + passage + "\n").encode())
    bot = Bot.load([path])
    assert bot.ask(word) == f"[notes.txt:701-702]\n{passage}"
    assert bot.ask(word[:200]) is None


def test_maximum_batch_indexes_last_window(tmp_path: Path) -> None:
    paths = [tmp_path / f"{i}.md" for i in range(16)]
    for path in paths:
        path.write_bytes(b"." * 65536)
    paths[-1].write_bytes(b"." * 65531 + b"final")
    answer = Bot.load(paths).ask("final")
    assert answer and answer.startswith("[15.md:1-1]") and answer.endswith("final")
