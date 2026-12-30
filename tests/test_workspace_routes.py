"""Synthetic handbook routing at the process and private snapshot boundaries."""

import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools._workspace_routes import route
from tools._workspace_store import Store

requires_posix_store = pytest.mark.skipif(os.name != "posix", reason="POSIX store")


def _caller(
    directory: Path, question: str, *flags: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.workspace_routes",
            "--state-dir",
            str(directory),
            "--tenant",
            "red",
            "--thread",
            "case",
            *flags,
            question,
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )


@requires_posix_store
def test_independent_callers_and_fresh_lookup(tmp_path: Path) -> None:
    first = _caller(tmp_path, "PRIVATE_SAMPLE return my order")
    assert first.returncode == 0, first.stderr
    assert "30 days" in json.loads(first.stdout)["answer"]
    again = _caller(tmp_path, "How long?")
    assert again.returncode == 0, again.stderr
    assert json.loads(again.stdout)["trace"]["reason"] == "recalled"
    assert json.loads(first.stdout)["answer"] == json.loads(again.stdout)["answer"]
    snapshot = tmp_path / "workspace.json"
    assert snapshot.stat().st_mode & 0o777 == 0o600
    assert "PRIVATE_SAMPLE" not in snapshot.read_text() + first.stdout
    fresh = _caller(tmp_path, "How long?", "--fresh")
    assert fresh.returncode == 0, fresh.stderr
    assert json.loads(fresh.stdout)["source"] == ""
    assert json.loads(fresh.stdout)["trace"]["fresh"]
    assert not route(tmp_path, "red", "case", "How long?").source


@requires_posix_store
def test_scopes_and_topic_switch(tmp_path: Path) -> None:
    route(tmp_path, "red", "case", "login")
    assert not route(tmp_path, "blue", "case", "Why?").source
    assert not route(tmp_path, "red", "other", "Why?").source
    route(tmp_path, "blue", "case", "track my package")
    route(tmp_path, "red", "other", "refund")
    assert route(tmp_path, "red", "case", "Why?").source == "Sign-in recovery"
    route(tmp_path, "red", "case", "return", fresh=True)
    assert route(tmp_path, "red", "case", "When?").source == "Returns policy"
    assert route(tmp_path, "blue", "case", "When?").source == "Order tracking"
    assert route(tmp_path, "red", "other", "When?").source == "Returns policy"


@pytest.mark.parametrize(
    "question,reason",
    [
        ("reset password and track my parcel", "ambiguous"),
        ("what is the weather?", "unmatched"),
        ("/mcp password", "unsupported"),
    ],
)
@requires_posix_store
def test_fallback_breaks_recall(tmp_path: Path, question: str, reason: str) -> None:
    route(tmp_path, "red", "case", "login")
    reply = route(tmp_path, "red", "case", question)
    assert reply.source == ""
    assert reply.trace.reason == reason
    assert reply.trace.operation == "none"
    assert not route(tmp_path, "red", "case", "When?").source


@pytest.mark.parametrize(
    "tenant,thread,question",
    [
        ("green", "case", "login"),
        ("red", "../other", "login"),
        ("red", "case", "x" * 501),
        ("red", "case", ""),
        ("blue", "case", "track\norder"),
    ],
)
def test_invalid_input_has_no_effect(
    tmp_path: Path, tenant: str, thread: str, question: str
) -> None:
    with pytest.raises(ValueError):
        route(tmp_path, tenant, thread, question)
    assert not list(tmp_path.iterdir())


@requires_posix_store
def test_private_store_busy_unsafe_and_corrupt(tmp_path: Path) -> None:
    route(tmp_path, "red", "case", "login")
    snapshot = tmp_path / "workspace.json"
    original = snapshot.read_bytes()
    with closing(Store(tmp_path)):
        with pytest.raises(BlockingIOError):
            route(tmp_path, "red", "case", "refund")
    snapshot.chmod(0o644)
    with pytest.raises(OSError):
        route(tmp_path, "red", "case", "refund")
    assert snapshot.read_bytes() == original
    snapshot.chmod(0o600)
    snapshot.write_bytes(b"private-corrupt")
    failed = _caller(tmp_path, "private-question")
    assert failed.returncode != 0 and not failed.stdout
    assert "private-" not in failed.stderr and "Traceback" not in failed.stderr
    assert snapshot.read_bytes() == b"private-corrupt"


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"case": {"runs": []}},
        {"routes-v1": {"blue:case": "arbitrary-tool"}},
    ],
)
@requires_posix_store
def test_refuse_foreign_snapshots(tmp_path: Path, data: dict[str, object]) -> None:
    with closing(Store(tmp_path)) as store:
        store.save(data)
    snapshot = tmp_path / "workspace.json"
    original = snapshot.read_bytes()
    with pytest.raises(ValueError):
        route(tmp_path, "red", "case", "login", fresh=True)
    assert snapshot.read_bytes() == original


@requires_posix_store
def test_per_tenant_capacity(tmp_path: Path) -> None:
    with closing(Store(tmp_path)) as store:
        store.save({"routes-v1": {f"blue:{i}": "returns-policy" for i in range(50)}})
    assert route(tmp_path, "red", "case", "login").source
    assert route(tmp_path, "blue", "0", "tracking").source == "Order tracking"
    snapshot = tmp_path / "workspace.json"
    before = snapshot.read_bytes()
    with pytest.raises(OverflowError):
        route(tmp_path, "blue", "extra", "return")
    assert snapshot.read_bytes() == before


@requires_posix_store
def test_unavailable_citation_does_not_replace_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    route(tmp_path, "red", "case", "refund")
    snapshot = tmp_path / "workspace.json"
    before = snapshot.read_bytes()
    monkeypatch.setattr("tools._workspace_routes.answer", lambda term: ("", ""))
    with pytest.raises(OSError):
        route(tmp_path, "red", "case", "login")
    assert snapshot.read_bytes() == before


def test_non_posix_refuses_without_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if os.name == "posix":
        monkeypatch.setattr("tools._workspace_store.os", SimpleNamespace(name="nt"))
    else:
        failed = _caller(tmp_path, "private-question")
        assert failed.returncode == 1 and not failed.stdout
        assert failed.stderr and "private-question" not in failed.stderr
        assert "Traceback" not in failed.stderr
    with pytest.raises(OSError, match="requires POSIX"):
        route(tmp_path, "red", "case", "login")
    assert not list(tmp_path.iterdir())
