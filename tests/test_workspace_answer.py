"""Offline handbook cases and synthetic SnapLLM protocol checks."""

import http.client
import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from typing import Any

import pytest

from tools import _workspace_answer as answers

_MODEL = "qwen3-8b"
_TURN = dict(
    question="Refunds?",
    draft="Previous reply",
    source="Returns policy",
    runId="private",
)


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    state: dict[str, Any] = dict(
        requests=[],
        status=200,
        reply=dict(
            model=_MODEL,
            choices=[
                dict(
                    finish_reason="stop",
                    message=dict(role="assistant", content="Within 30 days."),
                )
            ],
        ),
    )

    class Stub(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            state["requests"].append(
                (
                    self.path,
                    json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
                )
            )
            data = state.get("raw", json.dumps(state["reply"]).encode())
            self.send_response(state["status"])
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 0), Stub) as stub:

        def local(host: str, port: int, timeout: float) -> http.client.HTTPConnection:
            assert (host, port, timeout) == ("127.0.0.1", 6930, 12)
            return http.client.HTTPConnection(host, stub.server_port, timeout=timeout)

        monkeypatch.setattr(answers, "HTTPConnection", local)
        thread = Thread(target=stub.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield state
        finally:
            stub.shutdown()
            thread.join()


@pytest.mark.parametrize(
    "tenant,actor", [("red", "robin"), ("blue", "studio"), ("green", "alice")]
)
def test_denied_before_model(server: dict[str, Any], tenant: str, actor: str) -> None:
    with pytest.raises(PermissionError):
        answers.respond(tenant, actor, "refund", [], model=_MODEL)
    assert not server["requests"]


def test_guard_inputs(server: dict[str, Any]) -> None:
    for question, history, model, rates in [
        ("refund\x00", [], _MODEL, None),
        ("x" * 501, [], _MODEL, None),
        ("refund", [_TURN] * 8, _MODEL, None),
        ("refund", [_TURN | {"draft": "\x00"}], _MODEL, None),
        ("refund", [], "latest", None),
        ("refund", [], _MODEL, (True, 1)),
    ]:
        with pytest.raises(ValueError):
            answers.respond("red", "alice", question, history, model=model, rates=rates)
    assert not server["requests"]


@pytest.mark.parametrize(
    "question,source",
    [
        ("Track package", "Order tracking"),
        ("How long?", "Returns policy"),
        ("Reset password", "Sign-in recovery"),
        ("Where are your stores?", ""),
    ],
)
def test_grounding(question: str, source: str) -> None:
    draft, citation, stats = answers.respond("blue", "bob", question, [_TURN])
    assert citation == source
    if question == "How long?":
        assert "30 days" in draft
    assert stats == dict(
        latencyMs=stats["latencyMs"],
        model=False,
        promptTokens=None,
        completionTokens=None,
        costNusd=None,
    )
    assert type(stats["latencyMs"]) is int and stats["latencyMs"] >= 0


def test_miss_skips_model(server: dict[str, Any]) -> None:
    _, source, stats = answers.respond("red", "alice", "Warranty?", [], model=_MODEL)
    assert not source and not stats["model"] and not server["requests"]


@pytest.mark.parametrize(
    "usage,rates,cost",
    [
        (None, (2, 3), None),
        ((8, 4), None, None),
        ((8, 4), (2, 3), 28),
        ((0, 0), (0, 3), 0),
    ],
)
def test_local_model(
    server: dict[str, Any],
    usage: tuple[int, int] | None,
    rates: tuple[int, int] | None,
    cost: int | None,
) -> None:
    history = [_TURN | dict(runId=f"secret-{i}", draft=f"prior-{i}") for i in range(4)]
    if usage is not None:
        server["reply"]["usage"] = dict(
            prompt_tokens=usage[0], completion_tokens=usage[1]
        )
    draft, source, stats = answers.respond(
        "red", "alice", "How long?", history, model=_MODEL, rates=rates
    )
    assert (
        draft == "Within 30 days." and _MODEL in source and "Returns policy" in source
    )
    assert stats["model"] is True and stats["costNusd"] == cost
    assert (stats["promptTokens"], stats["completionTokens"]) == (usage or (None, None))
    ((path, request),) = server["requests"]
    assert path == "/v1/chat/completions" and request["model"] == _MODEL
    assert (
        request["stream"] is False
        and request["max_tokens"] == 512
        and "tools" not in request
    )
    sent = json.dumps(request["messages"])
    assert "secret-" not in sent and "prior-0" not in sent
    assert sent.index("prior-1") < sent.index("prior-2") < sent.index("prior-3")
    assert "30 days" in sent and "How long?" in sent


@pytest.mark.parametrize(
    "override",
    [
        dict(status=302),
        dict(raw=b"diagnostics"),
        dict(raw=b"x" * 65537),
        dict(raw=b'{"model":1,"model":2}'),
        dict(reply=[]),
        dict(reply=dict(model="other")),
        dict(reply=dict(choices=[])),
        dict(reply=dict(usage=dict(prompt_tokens=True, completion_tokens=1))),
        dict(
            reply=dict(usage=dict(prompt_tokens=2, completion_tokens=3, total_tokens=9))
        ),
        dict(reply=dict(usage=dict(prompt_tokens=2, completion_tokens=513))),
    ],
)
def test_invalid_provider(server: dict[str, Any], override: dict[str, Any]) -> None:
    if isinstance(override.get("reply"), dict):
        server["reply"].update(override["reply"])
    else:
        server.update(override)
    with pytest.raises(OSError) as error:
        answers.respond("blue", "alice", "refund", [], model=_MODEL)
    assert not error.value.args and len(server["requests"]) == 1


@pytest.mark.parametrize("reasoning", ["", "\nprivate marker\n"])
def test_local_model_returns_only_final_answer(
    server: dict[str, Any],
    reasoning: str,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    server["reply"]["choices"][0]["message"][
        "content"
    ] = f"\n<think>{reasoning}</think>\n\nWithin 30 days.\n"
    result = answers.respond("blue", "bob", "refund", [], model=_MODEL)
    assert result[0] == "Within 30 days."
    assert "private marker" not in repr(result) + caplog.text + repr(
        capsys.readouterr()
    )


@pytest.mark.parametrize(
    "message",
    [
        dict(content=""),
        dict(content="x" * 1501),
        dict(content="a\x00b"),
        dict(content="<think>private</think>"),
        dict(content="<think>private</think>  \n"),
        dict(content="<think>private"),
        dict(content="prefix<think>private</think>reply"),
        dict(content="<think><think>private</think>reply"),
        dict(content="<think>private</think><think>again</think>reply"),
        dict(content="<think>private</think><script>reply</script>"),
        dict(content="<think>private</think>reply\x00"),
        dict(content="<think>private</think>" + "x" * 1501),
        dict(content="\ud800"),
        dict(role="tool"),
        dict(tool_calls=[{}]),
        dict(function_call={}),
    ],
)
def test_invalid_message(server: dict[str, Any], message: dict[str, Any]) -> None:
    server["reply"]["choices"][0]["message"].update(message)
    with pytest.raises(OSError):
        answers.respond("blue", "bob", "refund", [], model=_MODEL)


def test_explicit_small_model_no_substitution(server: dict[str, Any]) -> None:
    with pytest.raises(OSError):
        answers.respond("red", "alice", "returns", [], model="qwen3-1.7b")
    server["reply"]["model"] = "qwen3-1.7b"
    _, source, _ = answers.respond("red", "alice", "returns", [], model="qwen3-1.7b")
    assert "qwen3-1.7b" in source
    assert server["requests"][-1][1]["model"] == "qwen3-1.7b"
