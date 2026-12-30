"""Wire-level checks for the private, single-turn AG-UI subset."""

import json
from typing import Any

import pytest

from tools._workspace_agui import answer, events, parse


def _request() -> dict[str, Any]:
    return {
        "threadId": "thread_1",
        "runId": "run-1",
        "messages": [{"id": "m", "role": "user", "content": "  Reset password? "}],
    }


@pytest.mark.parametrize(
    "extra",
    [
        {"threadId": None},
        {"threadId": "../x"},
        {"runId": "é"},
        {"runId": "a" * 65},
        {"runId": ""},
        {"messages": []},
        {"messages": _request()["messages"] * 2},
        {"messages": [None]},
        {"messages": "x"},
        {"tools": [{"name": "execute"}]},
        {"context": [{}]},
        {"state": {"approved": True}},
        {"forwardedProps": []},
        {"tools": None},
        {"protocolVersion": "2.0"},
        {"protocolVersion": 1},
        {"action": "approve"},
    ],
)
def test_invalid_request(extra: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        parse({**_request(), **extra})


@pytest.mark.parametrize(
    "extra",
    [
        {"role": "system"},
        {"id": "bad\n"},
        {"id": 1},
        {"toolCalls": []},
        {"content": ["text"]},
        {"content": "  "},
        {"content": "x" * 501},
        {"content": "\nhello"},
        {"content": "hello\x85"},
        {"content": "x\udfff"},
    ],
)
def test_invalid_message(extra: dict[str, Any]) -> None:
    request = _request()
    request["messages"][0].update(extra)
    with pytest.raises(ValueError):
        parse(request)


def test_parse_minimal_and_standard_request() -> None:
    request = _request()
    assert parse(request) == ("thread_1", "run-1", "Reset password?")
    request.update(
        tools=[],
        context=[],
        state={},
        forwardedProps={},
        protocolVersion="1.0",
        threadId="x" * 64,
    )
    request["messages"][0]["content"] = " é" + "🌳" * 499 + " "
    assert parse(request) == ("x" * 64, "run-1", "é" + "🌳" * 499)


@pytest.mark.parametrize(
    "question, label, phrase",
    [
        ("How do I reset my password?", "Sign-in recovery", "Forgot password"),
        ("What is the returns policy?", "Returns policy", "30 days"),
        ("Where is my order?", "Order tracking", "tracking link"),
        ("What is the weather in London?", "", "No matching article"),
        ("???", "", "No matching article"),
    ],
)
def test_handbook(question: str, label: str, phrase: str) -> None:
    draft, source = answer(question)
    assert source == label
    assert phrase in draft


def test_stream_frames_and_identity() -> None:
    ids = {"threadId": "thread_1", "runId": "run-1"}
    draft = 'A "quoted" reply 🌳' * 10
    wire = b"".join(events({**ids, "draft": draft, "receipt": "hidden"}))
    assert b"\r" not in wire and wire.endswith(b"\n\n")
    frames = wire.decode("utf-8").split("\n\n")[:-1]
    assert all(f.startswith("data: ") and "\n" not in f for f in frames)
    start, first, *chunks, last, finish = [json.loads(f[6:]) for f in frames]
    assert start == {"type": "RUN_STARTED", **ids, "protocolVersion": "1.0"}
    assert finish == {"type": "RUN_FINISHED", **ids}
    mid = first["messageId"]
    assert isinstance(mid, str) and mid
    assert first == {
        "type": "TEXT_MESSAGE_START",
        "messageId": mid,
        "role": "assistant",
    }
    assert last == {"type": "TEXT_MESSAGE_END", "messageId": mid}
    for chunk in chunks:
        assert chunk["delta"]
        assert chunk == {
            "type": "TEXT_MESSAGE_CONTENT",
            "messageId": mid,
            "delta": chunk["delta"],
        }
    assert "".join(chunk["delta"] for chunk in chunks) == draft


def test_missing_reply_fails_before_first_frame() -> None:
    stream = events({"threadId": "t", "runId": "r", "draft": ""})
    with pytest.raises(ValueError):
        next(stream)


def test_missing_message_id_is_invalid() -> None:
    request = _request()
    del request["messages"][0]["id"]
    with pytest.raises(ValueError):
        parse(request)
