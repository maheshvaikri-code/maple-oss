"""End-to-end checks of the local Bot's command-line contract."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "apps" / "maple-bot" / "src"
_QUESTION = "What is the returns policy?"


def _run(*args: str, stdin: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-m", "maple_bot", *args],
        input=stdin,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (_ROOT, _SRC)))},
        timeout=15,
    )


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--demo", "guide.md"],
        ["--demo", "--ask"],
        ["--demo", "--ask", "one", "--ask", "two"],
        ["--demo", "--ask", " "],
        ["--demo", "--ask", "x" * 513],
        ["--demo", "--secret\x1b[2J"],
    ],
)
def test_usage_errors_do_not_echo_untrusted_arguments(args: list[str]) -> None:
    result = _run(*args)
    assert result.returncode == 2
    assert not result.stdout
    assert b"maple-bot" in result.stderr
    assert b"secret" not in result.stderr and b"\x1b" not in result.stderr
    assert b"Traceback" not in result.stderr


@pytest.mark.parametrize("line", [b"\xff", b"x" * 513, b"x" * 100_000, b""])
def test_invalid_stdin_stops_before_next_question(line: bytes) -> None:
    result = _run("--demo", stdin=line + b"\nreturns policy\n")
    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr and b"Traceback" not in result.stderr


def test_invalid_batch_does_not_disclose_results_or_paths(tmp_path: Path) -> None:
    guide = tmp_path / "guide.md"
    guide.write_text("Returns policy for visitors", encoding="utf-8")
    bad = tmp_path / "other.txt"
    bad.write_bytes(b"private\x1b[2J")
    result = _run(str(guide), str(bad), "--ask", _QUESTION)
    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr and os.fsencode(tmp_path) not in result.stderr
    assert b"private" not in result.stderr and b"\x1b" not in result.stderr


def test_help_includes_runnable_example() -> None:
    result = _run("--help")
    assert result.returncode == 0
    assert b"maple-bot --demo --ask" in result.stdout


def test_demo_once_ignores_stdin() -> None:
    result = _run("--demo", "--ask", _QUESTION, stdin=b"\xff")
    assert result.returncode == 0
    assert b"demo.md:1-1" in result.stdout and b"30 days" in result.stdout


def test_explicit_sources_repeat_until_quit(tmp_path: Path) -> None:
    first, second = tmp_path / "faq.md", tmp_path / "hours.txt"
    first.write_text("Cafe menu", encoding="utf-8")
    second.write_text("Opening hours on Sunday", encoding="utf-8")
    result = _run(
        str(first), str(second), stdin=b"unicorn\nopening hours\n/quit\nmenu\n"
    )
    assert result.returncode == 0
    assert b"faq.md" in result.stderr and b"hours.txt" in result.stderr
    assert b"No match" in result.stdout and b"hours.txt:1-1" in result.stdout
    assert b"Cafe menu" not in result.stdout
    assert b"Question" not in result.stdout + result.stderr


def test_full_length_question_and_eof() -> None:
    result = _run("--demo", stdin=("星" * 512 + "\r\n" + _QUESTION).encode())
    assert result.returncode == 0
    assert b"No match" in result.stdout and b"30 days" in result.stdout


def test_lone_carriage_return_at_eof_is_a_control_character() -> None:
    result = _run("--demo", stdin=b"returns policy\r")
    assert result.returncode == 2
    assert not result.stdout


def test_no_match_is_success_for_one_shot() -> None:
    result = _run("--demo", "--ask", "shipping insurance")
    assert result.returncode == 0
    assert b"No match" in result.stdout
    assert b"demo.md" in result.stderr
