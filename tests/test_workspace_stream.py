"""Wire contract for the private AG-UI /turn stream (ADR 260)."""

import json
from typing import Any

import pytest

from tools._workspace_agui import answer, parse, parse_turn, turn_events


def _request() -> dict[str, Any]:
    return {
        "threadId": "t",
        "runId": "r",
        "messages": [{"id": "m", "role": "user", "content": " returns? "}],
    }


@pytest.mark.parametrize("parent", [None, False, 1, [], "", "../x", "a" * 65])
def test_invalid_explicit_parent(parent: object) -> None:
    with pytest.raises(ValueError):
        parse_turn({**_request(), "parentRunId": parent})


@pytest.mark.parametrize(
    "extra",
    [
        {"tools": [{"name": "handbook_search"}]},
        {"state": {"status": "approved"}},
        {"messages": _request()["messages"] * 2},
        {"messages": [{"id": "m", "role": "tool", "content": "returns"}]},
        {"unknown": True},
    ],
)
def test_continuation_preserves_input_limits(extra: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        parse_turn({**_request(), "parentRunId": "prev", **extra})


def test_parent_supported_only_on_turn() -> None:
    body = _request()
    assert parse_turn(body) == ("t", "r", "returns?", None)
    body["parentRunId"] = "x" * 64
    assert parse_turn(body) == ("t", "r", "returns?", "x" * 64)
    with pytest.raises(ValueError):
        parse(body)


@pytest.mark.parametrize(
    "question,parent,source,status,revision",
    [
        ("returns", None, "Returns policy", "draft", 1),
        ("weather", "prev", "", "miss", 2),
    ],
)
def test_turn_sse_contract(
    question: str, parent: str | None, source: str, status: str, revision: int
) -> None:
    draft, label = answer(question)
    assert label == source
    ids = {"threadId": "t", "runId": "r"}
    snapshot = {**ids, "revision": revision, "status": status, "source": source}
    item = {**snapshot, "draft": draft, "question": question, "history": ["hidden"]}
    wire = b"".join(turn_events(item, parent))
    *frames, tail = wire.decode("utf-8").split("\n\n")
    assert tail == ""
    assert all(f.startswith("data: ") and "\n" not in f for f in frames)
    start, call, args, end, result, first, *chunks, last, state, finish = [
        json.loads(f[6:]) for f in frames
    ]
    expected = {"type": "RUN_STARTED", **ids, "protocolVersion": "1.0"}
    if parent:
        expected["parentRunId"] = parent
    assert start == expected
    tool = {"toolCallId": "lookup:r"}
    assert call == {
        "type": "TOOL_CALL_START",
        **tool,
        "toolCallName": "handbook_search",
    }
    assert args == {"type": "TOOL_CALL_ARGS", **tool, "delta": "{}"}
    assert end == {"type": "TOOL_CALL_END", **tool}
    assert result == {
        "type": "TOOL_CALL_RESULT",
        **tool,
        "messageId": "result:r",
        "role": "tool",
        "content": source,
    }
    message = {"messageId": "assistant:r"}
    assert first == {"type": "TEXT_MESSAGE_START", **message, "role": "assistant"}
    for chunk in chunks:
        assert chunk["delta"]
        assert chunk == {
            "type": "TEXT_MESSAGE_CONTENT",
            **message,
            "delta": chunk["delta"],
        }
    assert "".join(chunk["delta"] for chunk in chunks) == draft
    assert last == {"type": "TEXT_MESSAGE_END", **message}
    assert state == {"type": "STATE_SNAPSHOT", "snapshot": snapshot}
    assert finish == {"type": "RUN_FINISHED", **ids}
