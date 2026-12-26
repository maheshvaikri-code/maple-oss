"""Join an agent's real event stream to a policy trace without payloads."""

import json
import os

import pytest

from maple.autonomy.events import EventStream
from maple.autonomy.guardrails import Guardrails, StagePolicy
from maple.autonomy.runs import InMemoryAgentRunStore
from maple.llm.registry import LLMProviderRegistry
from maple.llm.types import LLMResponse, TokenUsage
from maple.observe.adapters import AgentObserver
from maple.observe.contract import RateCard
from maple.observe.guardrails import GuardTrace
from maple.observe.ledger import Ledger

from .test_runs import ScriptedProvider, make_agent


@pytest.mark.skipif(os.name != "posix", reason="Private Observe ledger requires POSIX")
def test_agent_usage_and_decision_share_the_run(monkeypatch, tmp_path):
    monkeypatch.setitem(LLMProviderRegistry._providers, "run-test", ScriptedProvider)
    response = LLMResponse(
        content="PrivateAnswer", finish_reason="stop", usage=TokenUsage(8, 4, 12)
    )
    agent = make_agent([response])

    def complete(*args, **kwargs):
        agent.llm._track_usage(response)
        from maple.core.result import Result

        return Result.ok(response)

    monkeypatch.setattr(agent.llm, "complete", complete)
    tmp_path.chmod(0o700)
    ledger = Ledger(tmp_path / "trace.db", "org")
    events = EventStream(max_events=20)
    subscriber = AgentObserver(
        ledger, "worker", model="m", rates=RateCard("v1", 2, 5, 1, 1)
    )
    events.subscribe(subscriber).unwrap()
    agent.set_run_store(InMemoryAgentRunStore())
    agent.set_event_stream(events)
    trace = GuardTrace(ledger, producer="worker", trace_id="r1", agent="run-agent")
    policy = StagePolicy(
        json.dumps(
            {
                "schema": 1,
                "tenant": "org",
                "revision": "PrivateRevision",
                "stages": ["model.before"],
                "rules": [
                    {
                        "id": "PrivateRule",
                        "stage": "model.before",
                        "effect": "deny",
                        "when": {"key": "blocked", "op": "eq", "value": True},
                    }
                ],
            }
        )
    )
    agent.autonomy_config.guardrails = Guardrails(
        "org", policy, facts=lambda *args: {"blocked": False}, observe=trace
    )
    assert (
        agent.pursue_goal("PrivatePrompt", run_id="r1").unwrap().status == "completed"
    )
    report = trace.summary()
    assert subscriber.failures == 0
    assert report["cost_nusd"] == 36
    assert report["decisions"]["allow"] == 1
    assert "Private" not in json.dumps([e.to_dict() for e in ledger.read()] + [report])
