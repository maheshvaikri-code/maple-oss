# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Synthetic history exchange, including attacks with a recomputed checksum."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest

from maple.autonomy.workflow import (
    END,
    HistoryCheckpointStore,
    InMemoryCheckpointStore,
    Workflow,
    WorkflowCheckpoint,
)
from maple.timetravel._history import parse, sanitize

_FIELDS = ("count", "label")


def _history() -> list[dict[str, Any]]:
    return [
        WorkflowCheckpoint(
            "run",
            "inventory",
            {"count": step, "prompt": "private"},
            ["add"] * step,
            "add" if step < 2 else None,
            "running" if step < 2 else "completed",
            step,
            step + 1,
            10,
            10 + step,
        ).to_dict()
        for step in range(3)
    ]


def _encode(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def _reseal(doc: dict[str, Any]) -> bytes:
    doc.pop("checksum")
    return _encode({**doc, "checksum": hashlib.sha256(_encode(doc)).hexdigest()})


@pytest.mark.parametrize(
    "change",
    [
        {"version": 1},
        {"version": True},
        {"version": 3},
        {"step_count": False},
        {"step_count": 3},
        {"completed_nodes": []},
        {"completed_nodes": ["other"]},
        {"updated_at": 9},
        {"updated_at": 13},
        {"updated_at": True},
        {"status": "unknown"},
        {"status": []},
        {"status": "completed"},
        {"next_node": None},
        {"next_node": END},
        {"next_node": "unsafe/path"},
        {"state": {"count": []}},
        {"state": {"count": 2**63}},
        {"state": {"count": "\x00"}},
        {"state": {"label": "é" * 513}},
    ],
)
def test_invalid_frame_even_with_new_checksum(change: dict[str, Any]) -> None:
    frames = _history()
    doc = json.loads(sanitize("east", "batch", frames, _FIELDS))
    frames[1].update(change)
    doc["frames"][1].update(change)
    with pytest.raises(ValueError):
        sanitize("east", "batch", frames, _FIELDS)
    with pytest.raises(ValueError):
        parse("east", _reseal(doc), _FIELDS)


@pytest.mark.parametrize(
    "change",
    [
        {"workflow_name": "other"},
        {"run_id": "other"},
        {"created_at": 11},
        {"tenant": "west"},
        {"state": {"count": float("nan")}},
    ],
)
def test_reject_mixed_native_history(change: dict[str, Any]) -> None:
    frames = _history()
    frames[1].update(change)
    with pytest.raises(ValueError):
        sanitize("east", "batch", frames, _FIELDS)


@pytest.mark.parametrize(
    "name",
    [
        "_private",
        "prompt",
        "systemPrompt",
        "access_token",
        "apiKey",
        "password",
        "secret",
        "credentials",
        "decisions",
        "raw_error",
        "metadata",
        "Authorization",
        "auth",
        "sessionKey",
        "pwd",
        "db_dsn",
        "nested.key",
        "privateKey",
        "client-secret",
    ],
)
def test_sensitive_allowlist_refused(name: str) -> None:
    with pytest.raises(ValueError):
        sanitize("east", "batch", _history(), (name,))


def test_wire_format_integrity_and_tenant() -> None:
    raw = sanitize("east", "batch", _history(), _FIELDS)
    with pytest.raises(ValueError):
        parse("west", raw, _FIELDS)
    with pytest.raises(ValueError):
        parse("east", raw, ("label",))
    for invalid in (
        b"[]",
        b"{",
        b"\xff",
        b"[" * 2000 + b"]" * 2000,
        raw.replace(b"east", b"west"),
        raw.replace(b"batch", b"other"),
        b'{"tenant":"east",' + raw[1:],
        b" " * (1024 * 1024) + raw,
        raw.replace(b'"count":0', b'"count":NaN'),
    ):
        with pytest.raises(ValueError):
            parse("east", invalid, _FIELDS)
    patch: dict[str, Any]
    for patch in (
        {"format": "future"},
        {"source": "../foreign"},
        {"provenance": {}},
        {"tenant": "west"},
        {"frames": []},
        {"extra": "hidden"},
    ):
        with pytest.raises(ValueError):
            parse("east", _reseal({**json.loads(raw), **patch}), _FIELDS)
    for patch in ({"state": {"prompt": "hidden"}}, {"error": "hidden"}):
        doc = json.loads(raw)
        doc["frames"][0].update(patch)
        with pytest.raises(ValueError):
            parse("east", _reseal(doc), _FIELDS)


def test_export_limits() -> None:
    frames = _history()
    for source in ("", "file:///batch", "a" * 129):
        with pytest.raises(ValueError):
            sanitize("east", source, frames, _FIELDS)
    invalid_inputs: list[list[dict[str, Any]]] = [[], frames * 342, [{}]]
    for invalid in invalid_inputs:
        with pytest.raises(ValueError):
            sanitize("east", "batch", invalid, _FIELDS)
    for fields in (("label", "label"), tuple(f"a{i}" for i in range(65))):
        with pytest.raises(ValueError):
            sanitize("east", "batch", frames, fields)
    base = frames[0]
    base["state"] = {"label": "é" * 512}
    raw = sanitize("east", "batch", [base], _FIELDS)
    assert parse("east", raw, _FIELDS)["frames"][0]["state"] == base["state"]
    with pytest.raises(ValueError):
        sanitize(
            "east", "batch", [dict(base, version=i + 1) for i in range(1024)], _FIELDS
        )


def test_native_inspection_keeps_only_approved_evidence() -> None:
    history = HistoryCheckpointStore(InMemoryCheckpointStore())
    flow = Workflow("inventory", checkpoint_store=history)
    calls = []

    def add(ctx: Any) -> dict[str, Any]:
        calls.append(True)
        return {"count": ctx.state["count"] + 1, "label": None}

    flow.add_node("add", add).unwrap()
    flow.set_entry_point("add").unwrap()
    flow.add_edge("add", None).unwrap()
    flow.run(
        {"count": 3, "private": {"credential": "hidden"}}, run_id="private-run"
    ).unwrap()
    frames = [item.to_dict() for item in history.history("private-run").unwrap()]
    raw = sanitize("east", "batch", frames, _FIELDS)
    assert raw == sanitize("east", "batch", frames, ("label", "count"))
    assert b"hidden" not in raw and b"private" not in raw
    result = parse("east", raw, _FIELDS)
    assert result["workflow"] == "inventory" and result["source"] == "batch"
    assert [f["state"] for f in result["frames"]] == [
        {"count": 3},
        {"count": 4, "label": None},
    ]
    assert calls == [True]


def test_retained_interruption_parallel_and_failure() -> None:
    start = dict(
        _history()[0], version=5, status="interrupted", interrupt_payload="hidden"
    )
    resumed = dict(start, version=6, status="running", interrupt_payload=None)
    joined = dict(
        resumed,
        version=7,
        completed_nodes=["add", "a", "b"],
        step_count=1,
        next_node="join",
    )
    failed = dict(joined, version=8, status="failed", error={"message": "hidden"})
    start["_child"] = {"state": {"count": "hidden"}}
    raw = sanitize("east", "batch", [start, resumed, joined, failed], ())
    assert b"hidden" not in raw
    frames = parse("east", raw, ())["frames"]
    assert frames[-1]["status"] == "failed" and frames[-1]["state"] == {}


@pytest.mark.parametrize(
    "extra,join",
    [
        ([f"b{i}" for i in range(65)], "join"),
        (["b", "b"], "join"),
        (["add"], "join"),
        (["b"], "b"),
        (["b"], None),
    ],
)
def test_invalid_parallel_commit(extra: list[str], join: str | None) -> None:
    frames = _history()
    doc = json.loads(sanitize("east", "batch", frames, _FIELDS))
    for frame in (frames[-1], doc["frames"][-1]):
        frame["completed_nodes"].extend(extra)
        frame["next_node"] = join
        frame["status"] = "running" if join else "completed"
    with pytest.raises(ValueError):
        sanitize("east", "batch", frames, _FIELDS)
    with pytest.raises(ValueError):
        parse("east", _reseal(doc), _FIELDS)


def test_full_parallel_commit() -> None:
    frames = _history()
    frames[-1]["completed_nodes"].extend(f"b{i}" for i in range(64))
    frames[-1].update(next_node="join", status="running")
    data = sanitize("east", "batch", frames, _FIELDS)
    assert parse("east", data, _FIELDS)["frames"][-1]["next_node"] == "join"
