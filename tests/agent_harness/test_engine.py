"""Exercise the real agent loop with a local scripted provider."""

from __future__ import annotations

from typing import cast
from unittest.mock import Mock

import pytest

from maple.agent.config import Config
from maple.agent_harness._engine import Engine, RouteUnavailable
from maple.autonomy.agent import AutonomousAgent, AutonomousConfig
from maple.autonomy.tools import ToolRegistry
from maple.core.result import Result
from maple.llm.registry import LLMProviderRegistry
from maple.llm.types import LLMConfig, LLMResponse, TokenUsage, ToolCall


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Mock:
    model = Mock()
    model.complete.return_value = Result.ok(
        LLMResponse(content="ready", finish_reason="stop", usage=TokenUsage(2, 3, 1))
    )
    monkeypatch.setattr(LLMProviderRegistry, "create", lambda config: Result.ok(model))
    return model


def factory() -> AutonomousAgent:
    agent = AutonomousAgent(
        Config(agent_id="tester", broker_url="memory://test"),
        AutonomousConfig(
            LLMConfig(provider="local", model="synthetic"),
            max_total_tokens=5,
            max_reasoning_steps=1,
        ),
    )
    agent.tool_registry = ToolRegistry()
    return agent


def skill(goal: str, memory: str) -> str:
    return "Check accuracy"


@pytest.mark.parametrize("stage", ["input", "context", "output"])
@pytest.mark.parametrize("decision", [False, 1, RuntimeError("sensitive")])
def test_policy_requires_explicit_allow(
    provider: Mock, stage: str, decision: object
) -> None:
    def policy(event: str, specialist: str, text: str) -> bool:
        if event != stage:
            return True
        if isinstance(decision, Exception):
            raise decision
        return cast(bool, decision)

    backup = Mock()
    engine = Engine(
        (("first", factory), ("backup", backup)), {"check": skill}, (policy,)
    )
    with pytest.raises(PermissionError, match=stage):
        engine.step("check", "goal", [])
    assert provider.complete.call_count == int(stage == "output")
    backup.assert_not_called()


@pytest.mark.parametrize(
    "problem", ["tools", "budget", "steps", "memory", "retries", "wrong_type"]
)
def test_unsafe_factory_never_dispatches(provider: Mock, problem: str) -> None:
    agent = factory()
    if problem == "tools":
        agent.tool_registry = AutonomousAgent(
            agent.config, agent.autonomy_config
        ).tool_registry
    elif problem == "budget":
        agent.autonomy_config.max_total_tokens = None
    elif problem == "steps":
        agent.autonomy_config.max_reasoning_steps = 2
    elif problem == "memory":
        agent.memory.working.add(key="other", content="unrelated")
    elif problem == "retries":
        agent.autonomy_config.max_output_retries = 1
    build = Mock(return_value=None if problem == "wrong_type" else agent)
    with pytest.raises(ValueError):
        Engine((("local", build),), {"check": skill}).step("check", "goal", [])
    provider.complete.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        LLMResponse(content="answer", finish_reason="stop"),
        LLMResponse(
            content="answer", finish_reason="stop", usage=TokenUsage(total_tokens=6)
        ),
        LLMResponse(content="partial", finish_reason="length", usage=TokenUsage()),
        LLMResponse(tool_calls=[ToolCall("t", "write_state", {})], usage=TokenUsage()),
        RouteUnavailable(),
    ],
)
def test_uncertain_outcome_never_retries(
    provider: Mock, response: LLMResponse | Exception
) -> None:
    if isinstance(response, Exception):
        provider.complete.side_effect = response
    else:
        provider.complete.return_value = Result.ok(response)
    backup = Mock()
    engine = Engine((("local", factory), ("backup", backup)), {"check": skill})
    with pytest.raises(RuntimeError):
        engine.step("check", "goal", [])
    provider.complete.assert_called_once()
    backup.assert_not_called()


def test_compaction_and_preflight_fallback(provider: Mock) -> None:
    unavailable = Mock(side_effect=RouteUnavailable)
    specialist = Mock(side_effect=skill)
    engine = Engine(
        (("offline", unavailable), ("local", factory)),
        {"check": specialist},
        context_bytes=6,
    )
    history = ["old", "é", "new"]
    assert engine.step("check", "goal", history) == dict(
        text="ready", route="local", tokens=5, attempts=2, dropped=1
    )
    assert history == ["old", "é", "new"]
    specialist.assert_called_once_with("goal", "é\nnew")
    messages = provider.complete.call_args.args[0]
    assert "old" not in str(messages)
    assert "é" in messages[1].content and "new" in messages[1].content
    assert "goal" in messages[2].content and "Check accuracy" in messages[2].content
    assert provider.complete.call_args.kwargs["tools"] is None


def test_no_skipping_over_oversize_entry(provider: Mock) -> None:
    specialist = Mock(side_effect=skill)
    engine = Engine((("local", factory),), {"check": specialist}, context_bytes=3)
    assert engine.step("check", "goal", ["a", "éé"])["dropped"] == 2
    specialist.assert_called_once_with("goal", "")


def test_no_fallback_on_unexpected_factory_error() -> None:
    backup = Mock()
    routes = (("first", Mock(side_effect=TimeoutError)), ("second", backup))
    with pytest.raises(TimeoutError):
        Engine(routes, {"check": skill}).step("check", "goal", [])
    backup.assert_not_called()


def test_fallback_exhaustion() -> None:
    unavailable = Mock(side_effect=RouteUnavailable)
    with pytest.raises(RouteUnavailable):
        Engine((("local", unavailable),), {"check": skill}).step("check", "goal", [])
    unavailable.assert_called_once()


@pytest.mark.parametrize(
    "routes",
    [
        (),
        (("bad label", factory),),
        (("a", factory),) * 2,
        (("a", None),),
        tuple((str(i), factory) for i in range(9)),
    ],
)
def test_malformed_routes(routes: tuple) -> None:
    with pytest.raises(ValueError):
        Engine(routes, {"check": skill})


@pytest.mark.parametrize(
    "goal,history",
    [
        (" ", []),
        ("é" * 513, []),
        ("goal", ["x"] * 9),
        ("goal", ["é" * 2049]),
        ("goal", [None]),
        ("goal", "memory"),
    ],
)
def test_malformed_input_never_dispatches(goal: str, history: list[str]) -> None:
    build = Mock()
    with pytest.raises(ValueError):
        Engine((("local", build),), {"check": skill}).step("check", goal, history)
    build.assert_not_called()


@pytest.mark.parametrize("text", [" ", "é" * 2049, "\ud800"])
def test_malformed_skill_or_output(provider: Mock, text: str) -> None:
    with pytest.raises(ValueError):
        Engine((("local", factory),), {"check": lambda g, m: text}).step(
            "check", "goal", []
        )
    provider.complete.assert_not_called()
    provider.complete.return_value = Result.ok(
        LLMResponse(content=text, finish_reason="stop", usage=TokenUsage())
    )
    # Native pursue_goal rejects surrogates before returning text to the engine.
    expected = RuntimeError if text == "\ud800" else ValueError
    with pytest.raises(expected):
        Engine((("local", factory),), {"check": skill}).step("check", "goal", [])
    provider.complete.assert_called_once()


@pytest.mark.parametrize("reserve", [True, 0, 4, 1_000_001])
def test_insufficient_or_invalid_reserve_blocks_dispatch(
    provider: Mock, reserve: int
) -> None:
    engine = Engine((("local", factory),), {"check": skill})
    with pytest.raises(ValueError):
        engine.step("check", "goal", [], reserve=reserve)
    provider.complete.assert_not_called()


def test_reflection_cannot_trigger_a_second_model_call(provider: Mock) -> None:
    agent = factory()
    agent.autonomy_config.reflection_frequency = 1
    engine = Engine((("local", lambda: agent),), {"check": skill})
    with pytest.raises(ValueError):
        engine.step("check", "goal", [])
    provider.complete.assert_not_called()
