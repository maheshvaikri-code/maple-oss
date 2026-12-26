"""Counting probes for agent policy boundaries, using local effects only."""

import asyncio
from unittest.mock import Mock

import pytest

from maple.autonomy._stage_policy import Decision
from maple.autonomy.agent import Goal
from maple.autonomy.approval import InMemoryApprovalStore
from maple.autonomy.runs import InMemoryAgentRunStore
from maple.autonomy.tools import Tool, create_handoff_tool
from maple.core.result import Result
from maple.llm.registry import LLMProviderRegistry
from maple.llm.types import LLMResponse, ToolCall

from .test_runs import ScriptedProvider, make_agent


class Policy:
    def __init__(self, deny):
        self.deny = deny
        self.calls = []

    def check(self, stage, target, value):
        self.calls.append((stage, target, value))
        return Decision("v1", "deny" if stage == self.deny else "allow", "test")


@pytest.fixture(params=["sync", "async"])
def invoke(request):
    def run(agent, method, *args, **kwargs):
        if request.param == "async":
            return asyncio.run(getattr(agent, method + "_async")(*args, **kwargs))
        return getattr(agent, method)(*args, **kwargs)

    return run


@pytest.fixture
def scenario(monkeypatch):
    monkeypatch.setitem(LLMProviderRegistry._providers, "run-test", ScriptedProvider)
    call = ToolCall(id="first", name="partner", arguments={"amount": 10})
    agent = make_agent(
        [
            LLMResponse(tool_calls=[call], finish_reason="tool_calls"),
            LLMResponse(content="private-answer", finish_reason="stop"),
        ]
    )
    handler = Mock(return_value=Result.ok("private-receipt"))
    tool = Tool(
        "partner",
        "local delegation",
        {"type": "object", "properties": {"amount": {"type": "integer"}}},
        handler,
        tags=["delegation", "handoff"],
    )
    assert agent.register_tool(tool).is_ok()
    agent.memory.working.get_context = Mock(return_value="")
    agent.memory.working.add = Mock()
    return agent, handler


@pytest.mark.parametrize(
    "stage,models,effects,writes",
    [
        ("run.start", 0, 0, 0),
        ("memory.read", 0, 0, 0),
        ("model.before", 0, 0, 0),
        ("model.after", 1, 0, 0),
        ("tool.before", 1, 0, 0),
        ("handoff.before", 1, 0, 0),
        ("handoff.after", 1, 1, 0),
        ("tool.after", 1, 1, 0),
        ("memory.write", 1, 1, 0),
        ("run.end", 2, 1, 1),
        (None, 2, 1, 1),
    ],
)
def test_agent_boundary_stops_dispatch(
    scenario, invoke, stage, models, effects, writes
):
    agent, handler = scenario
    agent.autonomy_config.guardrails = Policy(stage)
    agent.autonomy_config.max_output_retries = 1
    result = invoke(agent, "pursue_goal", "goal")
    assert len(agent.llm.responses) == 2 - models
    assert handler.call_count == effects
    assert agent.memory.working.add.call_count == writes
    if stage in ("run.start", "memory.read"):
        agent.memory.working.get_context.assert_not_called()
    if stage:
        error = result.unwrap_err() if result.is_err() else result.unwrap().result
        assert error["errorType"] == "AGENT_STAGE_BLOCKED"
        assert "private-" not in str(
            result.unwrap_err() if result.is_err() else result.unwrap()
        )
    else:
        assert result.unwrap().result == "private-answer"


@pytest.mark.parametrize(
    "decision",
    [
        RuntimeError("private-failure"),
        True,
        Decision("v1", "require_approval", "review"),
    ],
)
def test_policy_errors_fail_closed(scenario, decision):
    agent, handler = scenario
    guard = Mock()
    guard.check.side_effect = [decision]
    agent.autonomy_config.guardrails = guard
    result = agent.pursue_goal("goal")
    assert result.is_err()
    assert "private-" not in str(result.unwrap_err())
    assert len(agent.llm.responses) == 2
    handler.assert_not_called()


@pytest.mark.parametrize(
    "stage", ["run.start", "tool.before", "handoff.before", "tool.after"]
)
def test_resume_rechecks_edited_approval(scenario, invoke, stage):
    agent, handler = scenario
    agent.set_run_store(InMemoryAgentRunStore())
    agent.set_approval_store(InMemoryApprovalStore())
    agent.autonomy_config.require_approval_for = ["partner"]
    goal = invoke(agent, "pursue_goal", "goal", run_id="run").unwrap()
    approval = goal.result["details"]["approval_id"]
    assert agent.decide_approval(
        approval, approved=True, edited_arguments={"amount": 42}
    ).is_ok()
    agent.autonomy_config.guardrails = policy = Policy(stage)
    assert invoke(agent, "resume_run", "run").is_err()
    if stage != "run.start":
        assert ("tool.before", "partner", {"amount": 42}) in policy.calls
        assert agent.execute_approved_tool(approval).is_error
    assert handler.call_count == int(stage == "tool.after")
    assert len(agent.llm.responses) == 1


@pytest.mark.parametrize("stage", ["model.before", "model.after"])
def test_auxiliary_model_calls_are_guarded(scenario, stage):
    agent, _ = scenario
    agent.autonomy_config.guardrails = Policy(stage)
    goal = Goal("goal", "test")
    assert agent.decompose_goal(goal).is_err()
    assert "_maple_error" in agent._reflect(goal, [], 0)
    assert len(agent.llm.responses) == (2 if stage == "model.before" else 0)


def test_denied_result_prevents_followup_and_resume(scenario, invoke):
    agent, handler = scenario
    store = InMemoryAgentRunStore()
    agent.set_run_store(store)
    agent.autonomy_config.guardrails = Policy("tool.after")
    agent.llm.responses[0].tool_calls.append(
        ToolCall(id="second", name="partner", arguments={"amount": 11})
    )
    goal = invoke(agent, "pursue_goal", "goal", run_id="run").unwrap()
    assert goal.status == "failed"
    checkpoint = store.load("run").unwrap()
    assert checkpoint.status == "failed"
    assert "private-" not in str(checkpoint)
    assert invoke(agent, "resume_run", "run").is_err()
    handler.assert_called_once_with(amount=10)


def test_direct_approval_replay_revalidates_policy(scenario, invoke):
    agent, handler = scenario
    agent.set_run_store(InMemoryAgentRunStore())
    agent.set_approval_store(InMemoryApprovalStore())
    agent.autonomy_config.require_approval_for = ["partner"]
    goal = invoke(agent, "pursue_goal", "goal", run_id="run").unwrap()
    approval = goal.result["details"]["approval_id"]
    assert agent.decide_approval(approval, approved=True).is_ok()
    agent.autonomy_config.guardrails = Policy(None)
    assert not agent.execute_approved_tool(approval).is_error
    agent.autonomy_config.guardrails = Policy("handoff.after")
    replay = agent.execute_approved_tool(approval)
    assert replay.is_error and "private-" not in replay.content
    assert invoke(agent, "resume_run", "run").is_err()
    handler.assert_called_once_with(amount=10)


def test_streamed_model_output_checked_before_publication(scenario, invoke):
    agent, handler = scenario
    agent.autonomy_config.guardrails = Policy("model.after")
    agent.autonomy_config.stream_model_events = True
    agent._publish_model_chunk = Mock()
    agent.llm.responses = [LLMResponse(content="private-chunk", finish_reason="stop")]
    goal = invoke(agent, "pursue_goal", "goal").unwrap()
    assert goal.result["errorType"] == "AGENT_STAGE_BLOCKED"
    assert "private-" not in str(goal)
    agent._publish_model_chunk.assert_not_called()
    handler.assert_not_called()


def test_renamed_handoff_cannot_bypass_guard(scenario, invoke):
    agent, _ = scenario
    target = Mock(agent_id="receiver")
    tool = create_handoff_tool(target, name="custom", requires_approval=False)
    assert agent.register_tool(tool).is_ok()
    agent.llm.responses[0].tool_calls = [
        ToolCall(id="task", name="custom", arguments={"task": "inspect"})
    ]
    agent.autonomy_config.guardrails = policy = Policy("handoff.before")
    goal = invoke(agent, "pursue_goal", "goal").unwrap()
    assert goal.result["errorType"] == "AGENT_STAGE_BLOCKED"
    assert ("handoff.before", "custom", {"task": "inspect"}) in policy.calls
    target.pursue_goal.assert_not_called()
    target.pursue_goal_async.assert_not_called()
