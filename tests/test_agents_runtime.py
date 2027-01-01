# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline contract tests through the real autonomy loop."""

from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, StrictInt

from maple.agents._runtime import Gateway, Quota, agent, tool
from maple.autonomy.tools import Tool
from maple.core.result import Result
from maple.llm.provider import LLMProvider
from maple.llm.types import ChatMessage, LLMConfig, LLMResponse, TokenUsage, ToolCall


def answer(text: str = "ok") -> LLMResponse:
    return LLMResponse(content=text, usage=TokenUsage(2, 1, 3), finish_reason="stop")


class Fixture(LLMProvider):
    def __init__(self, *responses: LLMResponse) -> None:
        super().__init__(LLMConfig("offline", "fixture-v1"))
        self.responses = iter(responses)
        self.calls: list[tuple[list[ChatMessage], Any, Any]] = []

    def complete(
        self,
        messages: list[ChatMessage],
        tools: Any = None,
        temperature: Any = None,
        max_tokens: Any = None,
        stop: Any = None,
    ) -> Result[LLMResponse, dict[str, Any]]:
        self.calls.append((messages.copy(), tools, max_tokens))
        return Result.ok(next(self.responses))


def request(value: object = 2) -> LLMResponse:
    return LLMResponse(
        tool_calls=[ToolCall("one", "double", {"x": value})],
        usage=TokenUsage(2, 1, 3),
        finish_reason="tool_calls",
    )


@pytest.mark.parametrize(
    "usage", [None, TokenUsage(), TokenUsage(-1, 1, 0), TokenUsage(3, 2, 1)]
)
def test_invalid_usage_or_overrun_prevents_tool(usage: TokenUsage | None) -> None:
    calls = []

    @tool
    def double(x: int) -> int:
        calls.append(x)
        return 2 * x

    reply = request()
    reply.usage = usage
    with pytest.raises(ValueError):
        agent("safe", model=Fixture(reply), tools=[double], max_tokens=4).run("go")
    assert calls == []


def test_native_tool_round_trip_and_validation() -> None:
    calls = []

    @tool
    def double(x: int, offset: int = 0) -> int:
        """Double a number."""
        calls.append(x)
        return 2 * x + offset

    assert isinstance(double, Tool)
    assert double.execute(x=True).is_err()
    assert double.execute(x=2, extra=True).is_err()
    model = Fixture(request("2"), request(), answer("four"))
    worker = agent(
        "calc", model=model, tools=[double], instructions="Use math.", max_tokens=6
    )
    with pytest.raises(ValueError):
        worker.run("bad")
    assert calls == []
    result = worker.run("two")
    assert (result.output, result.tokens, result.steps) == ("four", 6, 2)
    assert calls == [2]
    messages, definitions, limit = model.calls[-1]
    assert limit == 3
    assert [item.name for item in definitions] == ["double"]
    assert messages[0].content == "Use math."
    assert messages[-1].content == "4" and messages[-1].tool_call_id == "one"


def test_no_default_tools_and_bounded_steps() -> None:
    model = Fixture(request(), answer())
    with pytest.raises(ValueError):
        agent("empty", model=model).run("go")
    assert len(model.calls) == 1 and not model.calls[0][1]
    model = Fixture(LLMResponse(content="more", usage=TokenUsage(1)), answer())
    with pytest.raises(ValueError):
        agent("empty", model=model, max_steps=1).run("go")
    assert len(model.calls) == 1


def test_alias_factory_and_tenant_quota(tmp_path: Path) -> None:
    quota = Quota(tmp_path / "budget", {"tenant": 6}, window_seconds=2**30)
    instances = []

    def create() -> Fixture:
        model = Fixture(answer())
        instances.append(model)
        return model

    routes = Gateway({"small": create})
    red = agent(
        "bot", model="small", gateway=routes, quota=quota, tenant="red", max_tokens=3
    )
    assert red.run("one").output == red.run("two").output == "ok"
    with pytest.raises(ValueError):
        red.run("three")
    assert len(instances) == 2 and instances[0] is not instances[1]
    other = Gateway({"small": lambda: Fixture(answer("blue"))})
    assert (
        agent(
            "bot",
            model="small",
            gateway=other,
            quota=quota,
            tenant="blue",
            max_tokens=6,
        )
        .run("go")
        .output
        == "blue"
    )
    with pytest.raises(ValueError):
        agent("bot", model="unknown", gateway=routes)


class Output(BaseModel):
    count: StrictInt


def test_typed_output_and_middleware() -> None:
    events = []

    def hook(label: str) -> Any:
        def check(stage: str, value: Any) -> bool:
            events.append((stage, label, value))
            return True

        return check

    model = Fixture(answer('{"count": 7}'), answer('{"count": "hidden"}'))
    worker = agent(
        "bot", model=model, middleware=[hook("a"), hook("b")], output_model=Output
    )
    response = worker.run("go")
    assert response.output == Output(count=7)
    assert events == [
        ("before", "a", "go"),
        ("before", "b", "go"),
        ("after", "b", response),
        ("after", "a", response),
    ]
    with pytest.raises(ValueError) as error:
        worker.run("again")
    assert "hidden" not in str(error.value) and len(events) == 6


def test_fail_closed() -> None:
    model = Fixture(answer())
    with pytest.raises(ValueError):
        agent("a", model=model, middleware=[lambda *_: False]).run("go")
    assert not model.calls
    with pytest.raises(ValueError):
        agent("a", model=model, middleware=[lambda stage, _: stage == "before"]).run(
            "go"
        )
    assert len(model.calls) == 1

    def broken() -> Fixture:
        raise RuntimeError("sensitive")

    with pytest.raises(ValueError) as error:
        agent("a", model="default", gateway=Gateway({"default": broken})).run("go")
    assert "sensitive" not in str(error.value)


@pytest.mark.parametrize(
    "options",
    [
        {"max_steps": True},
        {"max_steps": 33},
        {"max_tokens": 0},
        {"max_tokens": 1_000_001},
        {"instructions": "x" * 65537},
        {"tenant": "../other"},
        {"middleware": [False]},
        {"tools": ["shell"]},
        {"output_model": object},
        {"quota": 0},
    ],
)
def test_bad_configuration_does_not_dispatch(options: dict[str, Any]) -> None:
    model = Fixture(answer())
    with pytest.raises(ValueError):
        agent("safe", model=model, **options)
    assert model.calls == []


def test_bounded_goal_and_host_failures() -> None:
    @tool
    def double(x: int) -> int:
        raise RuntimeError("sensitive")

    assert "sensitive" not in str(double.execute(x=1).unwrap_err())
    model = Fixture(request(), answer())
    worker = agent("bot", model=model, tools=[double])
    for text in (" ", "x" * 65537):
        with pytest.raises(ValueError):
            worker.run(text)
    assert not model.calls
    with pytest.raises(ValueError) as error:
        worker.run("go")
    assert "sensitive" not in str(error.value)
    assert len(model.calls) == 1
    with pytest.raises(ValueError):
        agent("bot", model=model, tools=[double, double])


def test_failed_provider_does_not_refund_admission(tmp_path: Path) -> None:
    quota = Quota(tmp_path / "budget", {"tenant": 6}, window_seconds=2**30)
    model = Fixture(answer(""), answer())
    worker = agent("bot", model=model, quota=quota, max_tokens=6)
    with pytest.raises(ValueError):
        worker.run("go")
    with pytest.raises(ValueError):
        worker.run("again")
    assert len(model.calls) == 1


def test_throwing_middleware_prevents_dispatch() -> None:
    def deny(stage: str, value: object) -> bool:
        raise RuntimeError("sensitive")

    model = Fixture(answer())
    with pytest.raises(ValueError) as error:
        agent("bot", model=model, middleware=[deny]).run("go")
    assert "sensitive" not in str(error.value)
    assert not model.calls


def test_typed_retry_charges_all_attempts_and_preserves_quota(tmp_path: Path) -> None:
    model = Fixture(answer("{}"), answer('{"count": 2}'), answer())
    quota = Quota(tmp_path / "budget", {"tenant": 6}, window_seconds=2**30)
    worker = agent(
        "bot",
        model=model,
        quota=quota,
        max_tokens=6,
        output_model=Output,
        max_output_retries=1,
    )
    reply = worker.run("go")
    assert reply.output == Output(count=2)
    assert (reply.tokens, reply.steps) == (6, 2)
    with pytest.raises(ValueError):
        worker.run("again")
    assert [call[2] for call in model.calls] == [6, 3]


def test_typed_retry_never_exceeds_remaining_budget() -> None:
    model = Fixture(answer("{}"), answer('{"count": 2}'))
    with pytest.raises(ValueError):
        agent(
            "bot", model=model, max_tokens=3, output_model=Output, max_output_retries=3
        ).run("go")
    assert len(model.calls) == 1
    with pytest.raises(ValueError):
        agent("bot", model=model, max_output_retries=1)
    for invalid in (True, -1, 4):
        with pytest.raises(ValueError):
            agent("bot", model=model, output_model=Output, max_output_retries=invalid)
