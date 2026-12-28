"""Studio authoring fixtures stay offline and separate from durable workflows."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tools._studio_sandbox import sandbox


def _graph(**fields: Any) -> str:
    graph = {
        "version": 1,
        "name": "ticket",
        "state": {},
        "inputs": [],
        "entry": "read",
        "nodes": {"close": {"next": "__end__"}, "read": {"next": "close"}},
    }
    graph.update(fields)
    return json.dumps(graph)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"op": "graph", "text": []},
        {"op": "graph", "text": ""},
        {"op": "graph", "text": "x" * 65537},
        {"op": "harness", "tool": "other"},
        {"op": "simulate", "text": _graph()},
        {"op": "run", "text": _graph()},
        *(
            {"op": "simulate", "text": _graph(), "budget": value}
            for value in (-1, 65, True, None, 2.0)
        ),
    ],
)
def test_invalid_request_refused(body: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        sandbox(body)


@pytest.mark.parametrize(
    "text",
    [
        '{"name": "secret", "name": "duplicate"}',
        "secret",
        "[" * 2000 + "]" * 2000,
        _graph(entry="secret"),
        _graph(nodes={"read": {"next": "read"}}),
        _graph(nodes={"read": {"next": "__end__", "handler": "secret"}}),
    ],
)
def test_invalid_graph_never_simulated(text: str) -> None:
    reply = sandbox({"op": "simulate", "text": text, "budget": 2})
    assert not reply["valid"] and "report" not in reply
    assert reply["error"] and "secret" not in str(reply)


def test_graph_and_path_budget() -> None:
    text = _graph().ljust(65536)
    assert sandbox({"op": "graph", "text": text}) == {
        "valid": True,
        "name": "ticket",
        "entry": "read",
        "nodes": 2,
    }
    for budget in (0, 1, 2, 64):
        report = sandbox({"op": "simulate", "text": text, "budget": budget})["report"]
        assert report["reason"] == ("passed" if budget >= 2 else "cost_limit")
        assert report["attempted_tools"] == ["read", "close"][:budget]
        assert report["spent"] == min(2, budget)


@pytest.mark.parametrize(
    "text",
    [
        _graph(required_stages=["node.enter"]),
        _graph(max_steps=1),
        _graph(nodes={"read": {"next": "read"}}, max_steps=4),
        _graph(entry="close"),
        _graph(nodes={"read": {"subgraph": json.loads(_graph()), "next": "__end__"}}),
        _graph(
            nodes={
                "read": {"fork": ["x"], "join": "z"},
                "x": {},
                "z": {"next": "__end__"},
            }
        ),
    ],
)
def test_definition_valid_but_path_unsupported(text: str) -> None:
    reply = sandbox({"op": "simulate", "text": text, "budget": 2})
    assert reply["valid"] and reply["error"] and "report" not in reply


def test_harness_offline_scenarios() -> None:
    suite = sandbox({"op": "harness"})
    assert suite["passed"]
    assert {k: v["report"]["reason"] for k, v in suite["cases"].items()} == {
        "approved": "passed",
        "withheld": "approval_denied",
        "budget": "cost_limit",
        "tool_error": "tool_error",
        "wrong_output": "evaluation_failed",
    }


def test_author_checks_output_and_tool_sequence_without_echoing_content() -> None:
    body = dict(
        op="evaluate",
        expected="canary",
        observed="canary",
        tools="lookup, verify",
        actual="lookup,verify",
    )
    assert sandbox(body) == {"passed": True, "score": 1.0, "checks": []}
    report = sandbox(dict(body, observed="private", actual="verify,lookup"))
    assert not report["passed"]
    assert set(report["checks"]) == {"EVAL_OUTPUT_MISMATCH", "EVAL_TRAJECTORY_MISMATCH"}
    assert "canary" not in str(report) and "private" not in str(report)
    for invalid in (
        dict(body, actual=","),
        dict(body, expected="a" * 1025),
        dict(body, judge=True),
    ):
        with pytest.raises(ValueError):
            sandbox(invalid)


def test_bot_uses_only_demo_corpus() -> None:
    with pytest.raises(ValueError):
        sandbox(dict(op="bot", question="return", paths=["secret"]))
    result = sandbox(dict(op="bot", question="unused items"))
    if result["available"]:
        assert "30 days" in result["answer"]
    else:
        assert result == {"available": False}
