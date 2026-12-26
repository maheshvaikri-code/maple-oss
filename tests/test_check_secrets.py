"""Exercise the credential gate against isolated local Git objects."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from tools.check_secrets import has_secret

SCRIPT = Path(__file__).resolve().parents[1] / "tools/check_secrets.py"
TOKEN = b"ghp_" + b"X" * 36


@pytest.mark.parametrize(
    "sample",
    [
        TOKEN,
        b"github_pat_" + b"A" * 82,
        b"AKIA" + b"2" * 16,
        b"ASIA" + b"3" * 16,
        b"sk-proj-" + b"b" * 40,
        b"sk_live_" + b"C" * 24,
        b"xoxb-" + b"1" * 24,
        b"AIza" + b"Y" * 35,
        b"npm_" + b"z" * 36,
        b"pypi-" + b"a" * 80,
        *[
            b"-----BEGIN " + flavor + b"PRIVATE KEY-----"
            for flavor in (b"", b"RSA ", b"EC ", b"OPENSSH ", b"ENCRYPTED ")
        ],
        b"-----BEGIN PGP " + b"PRIVATE KEY BLOCK-----",
    ],
)
def test_binary_formats(sample: bytes) -> None:
    assert has_secret(b"\xff\x00" + sample + b"\x00")


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        [
            "git",
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=a@example.invalid",
            "-c",
            "commit.gpgSign=false",
            *args,
        ],
        cwd=root,
        text=True,
    ).strip()


def commit(root: Path, data: bytes, message: str = "fixture") -> str:
    (root / "sensitive-filename").write_bytes(data)
    git(root, "add", ".")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def scan(root: Path, *args: str) -> int:
    run = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *args], cwd=root, capture_output=True
    )
    output = run.stdout + run.stderr
    assert TOKEN not in output and b"sensitive-filename" not in output
    assert b"fatal:" not in output and b"Traceback" not in output
    return run.returncode


def test_deleted_binary_and_divergent_base(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    start = commit(tmp_path, b"ghp_example")
    base = commit(tmp_path, b"other branch")
    git(tmp_path, "checkout", "-q", "--detach", start)
    commit(tmp_path, b"\0\xff" + TOKEN)
    (tmp_path / "sensitive-filename").write_bytes(b"unstaged replacement")
    assert scan(tmp_path) == 1
    head = commit(tmp_path, b"clean")
    assert scan(tmp_path) == 0
    assert scan(tmp_path, "--base", head) == 0
    assert scan(tmp_path, "--base", base) == 1


def test_path_and_message(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    commit(tmp_path, b"ok", TOKEN.decode())
    assert scan(tmp_path) == 1
    (tmp_path / TOKEN.decode()).write_bytes(b"clean")
    commit(tmp_path, b"still clean")
    assert scan(tmp_path) == 1


def test_git_errors_and_invalid_input(tmp_path: Path) -> None:
    assert scan(tmp_path) == 2
    git(tmp_path, "init", "-q")
    assert scan(tmp_path) == 2
    head = commit(tmp_path, b"clean")
    for base in (head[:8], "0" * 40, TOKEN.decode(), "--all", head + "^"):
        assert scan(tmp_path, "--base", base) == 2
    (tmp_path / ".git/shallow").write_text(head + "\n")
    assert scan(tmp_path, "--base", head) == 2


def test_exact_aws_example_only() -> None:
    example = b"AKIA" + b"IOSFODNN7EXAMPLE"
    assert not has_secret(example)
    assert has_secret(example[:-1] + b"Z")


def test_scanner_and_fixtures_are_clean() -> None:
    assert not has_secret(SCRIPT.read_bytes())
    assert not has_secret(Path(__file__).read_bytes())
