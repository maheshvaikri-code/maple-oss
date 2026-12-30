"""Offline qualification of durable handbook handoffs and the rewrite boundary."""

import json
from typing import Any
from unittest.mock import Mock

import pytest

from tools import _workspace_agents as agents
from tools import _workspace_answer as answer
from tools._workspace_nodes import handlers

_MODEL = answer.MODELS[0]


def _payload(**changes: Any) -> dict[str, Any]:
    payload: dict[str, Any] = dict(
        tenant="red",
        actor="bob",
        thread="thread",
        run="run",
        parent=None,
        question="refund?",
        history=[],
        model=None,
    )
    return dict(payload, **changes)


def _drive(payload: dict[str, Any]) -> dict[str, Any]:
    nodes = handlers("red", payload["model"])
    assert set(nodes) == {"router", "researcher", "evaluator"}
    prior: dict[str, Any] = {}
    for stage in ("router", "researcher", "evaluator"):
        output = nodes[stage](payload, prior, "effect")
        prior = {stage: json.loads(json.dumps(output))}
    result: dict[str, Any] = prior["evaluator"]
    return result


@pytest.fixture(autouse=True)
def request_stub(monkeypatch: pytest.MonkeyPatch) -> Mock:
    stub = Mock(
        return_value=dict(
            model=_MODEL,
            choices=[
                dict(
                    finish_reason="stop",
                    message=dict(role="assistant", content="Within 30 days."),
                )
            ],
            usage=dict(prompt_tokens=12, completion_tokens=4),
        )
    )
    monkeypatch.setattr(answer, "_request", stub)
    return stub


def test_all_nodes_validate_binding_and_handoff(request_stub: Mock) -> None:
    nodes = handlers("red", _MODEL)
    payload = _payload(model=_MODEL)
    prior: dict[str, Any] = {}
    for name in ("router", "researcher", "evaluator"):
        node = nodes[name]
        for change in (dict(tenant="blue"), dict(actor="robin"), dict(model=None)):
            with pytest.raises(PermissionError):
                node(dict(payload, **change), prior, "effect")
        for change in (
            dict(question="/mcp book"),
            dict(document="private"),
            dict(parent="missing"),
            dict(history=None),
            dict(thread=""),
        ):
            with pytest.raises(ValueError):
                node(dict(payload, **change), prior, "effect")
        with pytest.raises(ValueError):
            node(payload, dict(prior, unexpected={}), "effect")
        if name != "evaluator":
            prior = {name: node(payload, prior, "effect")}
    prior["researcher"]["text"] = "Wrong evidence"
    with pytest.raises(ValueError):
        nodes["evaluator"](payload, prior, "effect")
    request_stub.assert_not_called()


def test_lexical_limit_and_invalid_bindings() -> None:
    with pytest.raises(PermissionError):
        handlers("other", None)
    with pytest.raises(ValueError):
        handlers("red", "unknown")
    history = [
        dict(runId=str(i), question="?", draft="!" * 1500, source="") for i in range(6)
    ]
    with pytest.raises(OverflowError):
        _drive(_payload(history=history, parent="5"))


@pytest.mark.parametrize("question", ["refund?", "login", "shipping", "unknown"])
def test_offline_stage_parity(question: str, request_stub: Mock) -> None:
    result = _drive(
        _payload(question=question, model=_MODEL if question == "unknown" else None)
    )
    draft, source, steps = agents.execute(
        "red", "bob", question, [], "", None, lambda _: None
    )
    assert result == dict(
        draft=draft,
        source=source,
        steps=steps,
        stats=dict(
            latencyMs=0,
            promptTokens=None,
            completionTokens=None,
            costNusd=None,
            model=False,
        ),
    )
    request_stub.assert_not_called()


def test_contextual_followup_and_unverified_rewrite(request_stub: Mock) -> None:
    history = [
        dict(
            runId=str(i),
            question="refund?" if i == 0 else "How long?",
            draft="prior",
            source="Returns policy",
        )
        for i in range(4)
    ]
    result = _drive(
        _payload(question="How long?", history=history, parent="3", model=_MODEL)
    )
    article, source = answer.answer("refund?")
    request_stub.assert_called_once_with("How long?", history[-3:], article, _MODEL)
    assert result["draft"] == "Within 30 days."
    assert result["source"].startswith(source) and _MODEL in result["source"]
    assert "unverified" in result["source"].lower()
    assert "unverified" in result["steps"][-1]["detail"].lower()
    assert result["stats"] == dict(
        latencyMs=0,
        promptTokens=12,
        completionTokens=4,
        costNusd=2400,
        model=True,
        modelId=_MODEL,
    )


@pytest.mark.parametrize(
    "change",
    [
        dict(model=answer.MODELS[1]),
        dict(error="failure"),
        dict(choices=[]),
        dict(usage=dict(prompt_tokens=1, completion_tokens=513)),
        dict(
            choices=[
                dict(
                    finish_reason="stop",
                    message=dict(role="assistant", content="<script>"),
                )
            ]
        ),
    ],
)
def test_bad_rewrite_never_returns_a_draft(
    change: dict[str, Any], request_stub: Mock
) -> None:
    request_stub.return_value.update(change)
    with pytest.raises(ValueError):
        _drive(_payload(model=_MODEL))
    request_stub.assert_called_once()
