"""Policy revision, projection and local single-use authorization tests."""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from maple.autonomy import guardrails
from maple.autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard
from maple.autonomy.workflow import WorkflowContext, WorkflowPause


def binding(**kwargs):
    policy = StagePolicy(
        json.dumps(
            {
                "schema": 1,
                "tenant": "acme",
                "revision": "v1",
                "stages": ["node.enter"],
                "rules": [
                    {
                        "id": "large",
                        "stage": "node.enter",
                        "target": "pay",
                        "effect": "require_approval",
                        "when": {"key": "amount", "op": "gte", "value": 10},
                    }
                ],
            }
        )
    )
    return Guardrails("acme", policy, **kwargs)


def test_projection_deadline_and_revision(monkeypatch):
    gate = binding()
    assert (
        gate.check("node.enter", "pay", {"amount": 9, "unused": "a b"}).effect
        == "allow"
    )
    assert gate.check("node.enter", "pay", {}).effect == "deny"
    assert gate.check("invalid", "pay", {}).effect == "deny"
    assert gate.check("node.exit", "pay", {}).effect == "allow"
    with pytest.raises(ValueError):
        Guardrails("other", gate.policy)
    revisions = iter(["v1", "v2"])
    assert (
        binding(current_revision=lambda: next(revisions))
        .check("node.enter", "pay", {"amount": 9})
        .effect
        == "deny"
    )
    assert (
        binding(current_revision=lambda: 1 / 0).check("node.exit", "pay", {}).effect
        == "deny"
    )
    now = [1.0]
    monkeypatch.setattr(guardrails, "monotonic", lambda: now[0])

    def slow(stage, target, value):
        now[0] += 10
        return {"amount": 0}

    assert binding(facts=slow).check("node.enter", "pay", {}).effect == "deny"


def request(guard, ctx):
    with pytest.raises(WorkflowPause) as pause:
        guard("node.enter", "pay", ctx)
    return pause.value.payload["request_id"]


CTX = WorkflowContext({"amount": 10}, "run", "pay", workflow_name="invoice")


@pytest.mark.parametrize(
    "change",
    [
        {"workflow_name": "other"},
        {"run_id": "other"},
        {"step_count": 1},
        {"retry_count": 1},
        {"resume_value": "changed"},
        {"state": {"amount": 11}},
    ],
)
def test_approval_scope(change):
    guard = WorkflowGuard(binding())
    token = request(guard, CTX)
    assert guard.approve(token, reviewer="staff")
    assert request(guard, replace(CTX, **change)) != token


def test_approval_expires(monkeypatch):
    now = [guardrails.monotonic()]
    monkeypatch.setattr(guardrails, "monotonic", lambda: now[0])
    guard = WorkflowGuard(binding(), ttl=5)
    token = request(guard, CTX)
    now[0] += 6
    assert not guard.approve(token, reviewer="staff")
    assert request(guard, CTX) != token


def test_one_consumption_under_contention():
    guard = WorkflowGuard(binding())
    token = request(guard, CTX)
    assert guard.approve(token, reviewer="staff")

    def consume(_):
        try:
            guard("node.enter", "pay", CTX)
        except WorkflowPause:
            return False
        return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(consume, range(16))) == 1


def test_real_agent_model_gate(monkeypatch):
    from maple.llm.registry import LLMProviderRegistry
    from maple.llm.types import LLMResponse

    from .test_runs import ScriptedProvider, make_agent

    monkeypatch.setitem(LLMProviderRegistry._providers, "run-test", ScriptedProvider)
    response = LLMResponse(content="not dispatched", finish_reason="stop")
    agent = make_agent([response])
    policy = StagePolicy(
        json.dumps(
            {
                "schema": 1,
                "tenant": "acme",
                "revision": "v1",
                "stages": ["model.before"],
                "rules": [
                    {
                        "id": "blocked",
                        "stage": "model.before",
                        "target": "run-v1",
                        "effect": "deny",
                    }
                ],
            }
        )
    )
    agent.autonomy_config.guardrails = Guardrails("acme", policy)
    result = agent.pursue_goal("synthetic")
    error = result.unwrap_err() if result.is_err() else result.unwrap().result
    assert error["errorType"] == "AGENT_STAGE_BLOCKED"
    assert agent.llm.responses == [response]
