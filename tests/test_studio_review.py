"""Scope, integrity and correlation checks for review preparation."""

import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from maple.observe import Event, Ledger
from tools._studio_history import _observations
from tools._studio_review import prepare_review


def test_review_exact_bytes_and_binding() -> None:
    text = json.dumps(
        dict(
            version=1,
            name="ticket",
            state={},
            inputs=[],
            entry="close",
            nodes={"close": {"next": "__end__"}},
        )
    )
    body = dict(op="prepare", text=text, version="1.0")
    result = prepare_review(body, "tenant", "workspace", 3)
    assert result == prepare_review(body, "tenant", "workspace", 3)
    assert json.loads(result["manifest"])["definition"] == text
    assert hashlib.sha256(result["manifest"].encode()).hexdigest() == result["sha256"]
    for other in (
        prepare_review(body, "other", "workspace", 3),
        prepare_review(body, "tenant", "other", 3),
        prepare_review(body, "tenant", "workspace", 4),
        prepare_review(dict(body, text=text + " "), "tenant", "workspace", 3),
        prepare_review(dict(body, version="2"), "tenant", "workspace", 3),
    ):
        assert other["sha256"] != result["sha256"]
    for extra in [
        dict(op="deploy"),
        dict(version="../bad"),
        dict(version=""),
        dict(text="{}"),
        dict(text=text + " " * 65536),
        dict(tenant="other"),
        dict(handler="do"),
    ]:
        with pytest.raises(ValueError):
            prepare_review({**body, **extra}, "tenant", "workspace", 3)


def test_observations_exact_workflow_and_run(tmp_path: Path) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError, match="ledger requires POSIX private storage"):
            Ledger(tmp_path / "observe.db", "tenant", capacity=110)
        assert not list(tmp_path.iterdir())
        return
    key = str(uuid4())
    ledger = Ledger(tmp_path / "observe.db", "tenant", capacity=110)
    event = Event(
        "tenant",
        "producer",
        "x",
        key,
        100,
        "workflow",
        "ok",
        "worker",
        workflow="ticket",
    )
    ledger.append(
        [
            event,
            replace(event, event_id="wrong", workflow="other"),
            replace(event, event_id="wrong-run", trace_id=str(uuid4())),
        ]
    )
    assert len(_observations(ledger, "tenant", key, "ticket")["events"]) == 1
    assert not _observations(ledger, "tenant", key, "none")["events"]
    with pytest.raises(ValueError):
        _observations(ledger, "other", key, "ticket")
    ledger.append(
        [replace(event, event_id=f"item{i}", timestamp_ms=101 + i) for i in range(100)]
    )
    report = _observations(ledger, "tenant", key, "ticket")
    assert (
        report["more"]
        and len(report["events"]) == 100
        and report["events"][0]["at"] == 101
    )
