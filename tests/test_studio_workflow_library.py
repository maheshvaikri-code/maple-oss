"""Private workflow library contract, including the real single-owner store."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import Mock

import pytest

from maple.durable import DurableError
from tests._studio_submissions import Submissions
from tools._studio_directory import Conflict
from tools._studio_graph_home import Home
from tools._studio_workflow_library import Library
from tools._workspace_store import Store

_Row = dict[str, Any]


@pytest.mark.parametrize("persistent", [True, False])
def test_home_refuses_non_posix_before_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, persistent: bool
) -> None:
    if os.name == "posix":
        monkeypatch.setattr("tools._studio_graph_home.os", SimpleNamespace(name="nt"))
    with ExitStack() as stack:
        with pytest.raises(OSError, match="requires POSIX"):
            Home(tmp_path, stack, persistent)
        assert not list(tmp_path.iterdir())


def _home(path: Path, stack: ExitStack, persistent: bool = True) -> Home:
    if os.name == "posix":
        return Home(path, stack, persistent)

    # Exercise workflow behavior across restarts without POSIX locks or permissions.
    def store(label: str) -> Store:
        snapshot = path / label

        def load() -> _Row:
            return json.loads(snapshot.read_bytes()) if snapshot.exists() else {}

        def save(state: _Row) -> None:
            snapshot.write_bytes(json.dumps(state).encode())

        return Mock(spec=Store, load=load, save=save)

    home = Mock(spec=Home, persistent=persistent)
    home._store.side_effect = store
    return home


@pytest.fixture
def library(tmp_path: Path) -> Iterator[Library]:
    with ExitStack() as stack:
        yield Library(_home(tmp_path, stack, False), "T", "P", "development")


def _save(trigger: str = "manual", handler: str = "uppercase") -> _Row:
    step = dict(
        name="one",
        source="input",
        handler=handler,
        group="",
        when="",
        retries=0,
        timeout=100,
        onError="stop",
    )
    return dict(
        id="",
        revision=0,
        label="Example",
        draft=dict(name="Test", steps=["one"], budget="1"),
        plan=dict(
            name="Test",
            steps=[step],
            inputType="string",
            outputType="string",
            output="one",
            trigger=trigger,
            event="invoice",
            interval=10,
        ),
    )


def _request(
    lib: Library, action: str, role: str = "author", policy: str = "1", **fields: Any
) -> _Row:
    return lib.request(role, dict(op="workflow", action=action, **fields), policy)


def _ref(state: _Row) -> _Row:
    item = state["items"][0]
    return dict(id=item["id"], revision=item["revision"])


def _release(lib: Library, trigger: str = "manual") -> _Row:
    saved = _request(lib, "save", **_save(trigger))
    pending = _request(lib, "propose", version=1, **_ref(saved))
    return _request(lib, "decide", "reviewer", approve=True, **_ref(pending))


def _run(state: _Row, nonce: str = "n", kind: str = "manual") -> _Row:
    return dict(**_ref(state), nonce=nonce, value="hello", kind=kind, event="invoice")


def test_invalid_commands_cannot_mutate_or_disclose(library: Library) -> None:
    data = _save()
    malformed: list[_Row] = [
        dict(label="../x"),
        dict(revision=False),
        dict(key="unused"),
        dict(draft={}),
        dict(draft=dict(data["draft"], steps=["unknown"])),
        dict(plan=dict(data["plan"], key="secret")),
    ]
    for bad in malformed:
        with pytest.raises(ValueError):
            _request(library, "save", **{**data, **bad})
    for role, action in [
        ("reader", "list"),
        ("reviewer", "save"),
        ("author", "decide"),
        ("reviewer", "preview"),
        ("reviewer", "run"),
    ]:
        with pytest.raises(DurableError):
            _request(library, action, role)
    assert _request(library, "list")["items"] == []


def test_unfinished_drafts_conflicts_archive_restore(library: Library) -> None:
    data: _Row = dict(_save(), draft=dict(name="", steps=[""], budget=""), plan=None)
    first = _request(library, "save", **data)
    assert not first["persistent"]
    assert _request(library, "list", "reviewer")["items"] == []
    with pytest.raises(Conflict):
        _request(library, "propose", version=1, **_ref(first))
    with pytest.raises(Conflict):
        _request(library, "save", **data)
    archived = _request(library, "archive", **_ref(first))
    with pytest.raises(Conflict):
        _request(library, "save", **{**data, **_ref(archived)})
    restored = _request(library, "unarchive", **_ref(archived))
    with pytest.raises(Conflict):
        _request(library, "save", **{**data, **_ref(first)})
    copy = _request(library, "save", **{**data, "label": "Copy"})
    assert _ref(copy) == _ref(restored) and len(copy["items"]) == 2


def test_pin_policy_rollback_redaction_and_replay(library: Library) -> None:
    data = _save()
    saved = _request(library, "save", **data)
    pending = _request(library, "propose", version=1, **_ref(saved))
    data["plan"]["steps"][0]["handler"] = "identity"
    pending["items"][0]["versions"][0]["plan"]["name"] = "changed"
    second = _request(library, "save", **{**data, **_ref(pending)})
    with pytest.raises(Conflict):
        _request(library, "decide", "reviewer", approve=True, **_ref(pending))
    reviewed = _request(library, "decide", "reviewer", approve=True, **_ref(second))
    versions = reviewed["items"][0]["versions"]
    assert versions[0]["plan"]["name"] == "Test" and versions[1] is None
    assert all(row["version"] == 1 for row in reviewed["audit"])
    with pytest.raises(Conflict):
        _request(library, "archive", **_ref(reviewed))
    ran = _request(library, "run", **_run(reviewed))
    evidence = ran["runs"][0]
    assert evidence["output"] == "HELLO"
    with pytest.raises(Conflict):
        _request(library, "run", **_run(ran))
    proposal = _request(library, "propose", version=2, **_ref(ran))
    active = _request(library, "decide", "reviewer", approve=True, **_ref(proposal))
    replay = _request(library, "replay", "reviewer", runId=evidence["id"])
    assert replay["result"]["output"] == "HELLO" and replay["runs"] == ran["runs"]
    rollback = _request(library, "propose", version=1, **_ref(active))
    rejected = _request(library, "decide", "reviewer", approve=False, **_ref(rollback))
    assert rejected["items"][0]["active"] == 2
    retry = _request(library, "propose", version=1, **_ref(rejected))
    rolled = _request(library, "decide", "reviewer", approve=True, **_ref(retry))
    assert rolled["items"][0]["active"] == 1
    pending = _request(library, "propose", version=2, **_ref(rolled))
    with pytest.raises(Conflict):
        _request(library, "decide", "reviewer", "2", approve=True, **_ref(pending))
    with pytest.raises(Conflict):
        _request(library, "run", policy="2", **_run(pending, "other"))
    fresh = _request(library, "propose", policy="2", version=2, **_ref(pending))
    assert fresh["items"][0]["active"] is None


def test_schedule_tick_is_due_once(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 100
    monkeypatch.setattr("tools._studio_workflow_library.time", lambda: now)
    state = _release(library, "schedule")
    assert state["items"][0]["due"] == 110
    with pytest.raises(Conflict):
        _request(library, "run", **_run(state, "tick", "schedule"))
    now = 110
    tick = _request(library, "run", **_run(state, "tick", "schedule"))
    assert tick["items"][0]["due"] == 120
    with pytest.raises(Conflict):
        _request(library, "run", **_run(tick, "next", "schedule"))
    stopped = _request(library, "deactivate", **_ref(tick))
    assert stopped["items"][0]["due"] is None
    with pytest.raises(Conflict):
        _request(library, "run", **_run(stopped))


def test_event_preview_and_run(library: Library) -> None:
    preview = _request(library, "preview", plan=_save()["plan"], value="hello")
    assert preview["result"]["output"] == "HELLO" and not preview["runs"]
    state = _release(library, "event")
    event = _run(state, "bill", "event")
    with pytest.raises(Conflict):
        _request(library, "run", **dict(event, event="other"))
    assert _request(library, "run", **event)["runs"][0]["kind"] == "event"


def test_restart_scopes_and_fresh_approval(tmp_path: Path) -> None:
    with ExitStack() as stack:
        home = _home(tmp_path, stack)
        lib = Library(home, "T", "P", "development")
        ran = _request(lib, "run", **_run(_release(lib)))
        assert ran["persistent"]
        with pytest.raises(DurableError):
            _request(Library(home, "T", "P", "production"), "list")
    with ExitStack() as stack:
        home = _home(tmp_path, stack)
        for scope in [
            ("T", "P", "staging"),
            ("T", "Q", "development"),
            ("U", "P", "development"),
        ]:
            assert not _request(Library(home, *scope), "list")["items"]
        lib = Library(home, "T", "P", "development")
        state = _request(lib, "list")
        assert state["items"][0]["versions"] == ran["items"][0]["versions"]
        assert not state["runs"] and not state["audit"]
        assert not _request(lib, "list", "reviewer")["items"]
        with pytest.raises(Conflict):
            _request(lib, "run", **_run(state))


def test_two_editors_same_revision_one_wins(library: Library) -> None:
    ref = _ref(_request(library, "save", **_save()))
    submissions = Submissions("T", "P", "test-only")
    submissions.library = library
    source = Mock(role="author", _tenant="T", _workspace="P")
    source._operator.user = "author"
    source._changes.return_value.current.return_value = (1, (), ())

    def save(handler: str) -> bool:
        body = dict(op="workflow", action="save", **_save(handler=handler))
        try:
            submissions.request(source, {**body, **ref})
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(save, ["identity", "uppercase"])) == 1
    assert len(_request(library, "list")["items"][0]["versions"]) == 2


def test_failed_store_write_cannot_publish_or_consume_nonce(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = _release(library)

    def fail(state: _Row) -> None:
        raise OSError("simulated disk failure")

    with monkeypatch.context() as patch:
        patch.setattr(library._store, "save", fail)
        with pytest.raises(OSError):
            _request(library, "run", **_run(state))
    after = _request(library, "list", "reviewer")
    assert _ref(after) == _ref(state)
    assert after["audit"] == state["audit"] and not after["runs"]
    assert _request(library, "run", **_run(state))["runs"][0]["output"] == "HELLO"


def test_run_eviction_keeps_nonce_consumed(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tools._studio_workflow_library._MAX_RUNS", 1)
    first = _request(library, "run", **_run(_release(library)))
    latest = _request(library, "run", **_run(first, "other"))
    assert len(latest["runs"]) == 1
    with pytest.raises(Conflict):
        _request(library, "replay", runId=first["runs"][0]["id"])
    with pytest.raises(Conflict):
        _request(library, "run", **_run(latest))


def test_stale_library_cannot_replace_definitions(tmp_path: Path) -> None:
    with ExitStack() as stack:
        home = _home(tmp_path, stack)
        first = Library(home, "T", "P", "development")
        second = Library(home, "T", "P", "development")
        _request(first, "save", **_save())
        with pytest.raises(Conflict):
            _request(second, "save", **_save())
        assert len(_request(first, "list")["items"]) == 1
