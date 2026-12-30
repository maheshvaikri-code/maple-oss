"""Drive actual durable workers in a disposable, private PostgreSQL cluster."""

from __future__ import annotations

import os
import shutil
import sys
from contextlib import ExitStack, closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterator

import pytest

from maple.durable import Database, DurableError
from tests.studio_lab import _cluster
from tools._workspace_engine import Uncertain, _progress, drive, install, worker
from tools._workspace_state import Conflict


@pytest.fixture
def db() -> Iterator[Database]:
    if (
        os.name != "posix"
        or sys.version_info < (3, 11)
        or not shutil.which("initdb")
        or os.geteuid() == 0
    ):
        pytest.skip("unprivileged PostgreSQL lab required")
    pytest.importorskip("pg8000")
    with TemporaryDirectory(prefix="engine-") as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute("CREATE DATABASE maple_workspace_runtime")
        yield replace(owner, database="maple_workspace_runtime")


def payload(model: str | None = None) -> dict[str, Any]:
    return dict(
        tenant="red",
        actor="alice",
        thread="private",
        run="same",
        parent=None,
        question="sensitive",
        history=[],
        model=model,
    )


def test_reject_unscoped_database_and_node() -> None:
    local = Database("owner", "maple_workspace_runtime", unix_sock="/private")
    for wrong in (
        replace(local, database="postgres"),
        replace(local, host="localhost"),
        replace(local, unix_sock=None),
    ):
        with pytest.raises(DurableError, match="INVALID_DATABASE_CONFIG"):
            install(wrong, None)
        with pytest.raises(DurableError, match="INVALID_DATABASE_CONFIG"):
            drive(wrong, payload(), lambda _: None)
        with pytest.raises(DurableError, match="INVALID_DATABASE_CONFIG"):
            worker(wrong, "red", None, "router", "agent", lambda *_: {})
    with pytest.raises(DurableError, match="INVALID_NODE"):
        worker(local, "red", None, "other", "agent", lambda *_: {})

    with pytest.raises(DurableError, match="INVALID_MODEL"):
        install(local, "unknown")
    with pytest.raises(DurableError, match="INVALID_TENANT"):
        drive(local, {**payload(), "tenant": "other"}, lambda _: None)


def test_unknown_event_does_not_leak_arbitrary_labels() -> None:
    event = dict(
        revision=3, stage=-1, kind="sensitive", generation=None, action="private"
    )
    assert _progress(event) == dict(
        revision=3, stage="workflow", kind="transition", attempt=0
    )


def test_timeout_disconnect_then_replay_across_registrations(db: Database) -> None:
    install(db, None)
    data = payload()
    with pytest.raises(TimeoutError):
        drive(db, data, lambda _: None, timeout=0.1)

    def disconnect(event: dict[str, Any]) -> None:
        raise BrokenPipeError

    with pytest.raises(BrokenPipeError):
        drive(db, data, disconnect)
    for change in (dict(actor="bob"), dict(question="other"), dict(thread="new")):
        with pytest.raises(Conflict):
            drive(db, {**data, **change}, lambda _: None)

    events: list[dict[str, Any]] = []
    calls = []

    def handler(body: Any, prior: dict[str, Any], key: str) -> object:
        calls.append((body, prior, key))
        return {"private": len(calls)}

    with ExitStack() as stack:
        workers = {
            name: stack.enter_context(worker(db, "red", None, name, name, handler))
            for name in ("router", "researcher", "evaluator")
        }
        blue = stack.enter_context(
            worker(db, "blue", None, "router", "router", handler)
        )
        assert not blue.run_once()
        assert not workers["evaluator"].run_once()

        def advance(event: dict[str, Any]) -> None:
            events.append(event)
            if event["kind"] == "queued":
                assert workers[event["stage"]].run_once()

        assert drive(db, data, advance, timeout=5) == {"private": 3}
        assert not any(w.run_once() for w in workers.values())

    assert [c[:2] for c in calls] == [
        (data, {}),
        (data, {"router": {"private": 1}}),
        (data, {"researcher": {"private": 2}}),
    ]
    assert len({c[2] for c in calls}) == 3
    expected = [("workflow", "accepted", 0)]
    for node in workers:
        expected.extend(
            [(node, "queued", 0), (node, "claimed", 1), (node, "completed", 1)]
        )
    expected.append(("workflow", "succeeded", 0))
    assert events == [
        dict(revision=i, stage=s, kind=k, attempt=a)
        for i, (s, k, a) in enumerate(expected, 1)
    ]
    replay: list[dict[str, Any]] = []
    install(db, None)
    assert drive(db, data, replay.append, timeout=5) == {"private": 3}
    assert replay == events
    with pytest.raises(TimeoutError):
        drive(db, {**data, "tenant": "blue"}, lambda _: None, timeout=0.1)


def test_model_error_never_retries_or_crosses_versions(db: Database) -> None:
    model = "qwen3-8b"
    install(db, model)
    install(db, "qwen3-1.7b")
    attempts = []

    def fail(body: Any, prior: dict[str, Any], key: str) -> None:
        attempts.append(key)
        raise ValueError("sensitive")

    data = payload(model)
    events: list[dict[str, Any]] = []
    with pytest.raises(TimeoutError):
        drive(db, data, lambda _: None, timeout=0.1)
    with pytest.raises(Conflict):
        drive(db, payload("qwen3-1.7b"), lambda _: None)
    with worker(db, "red", "qwen3-1.7b", "router", "other", fail) as wrong:
        assert not wrong.run_once()
    for node in ("router", "researcher"):
        with worker(db, "red", model, node, node, lambda *_: {}) as stage:
            assert stage.run_once()
    with worker(db, "red", model, "evaluator", "eval", fail) as evaluator:
        assert evaluator.run_once()
        with pytest.raises(Uncertain):
            drive(db, data, events.append, timeout=5)
        assert not evaluator.run_once()
    assert len(attempts) == 1
    assert events[-1] == dict(
        revision=10, stage="evaluator", kind="uncertain", attempt=1
    )
