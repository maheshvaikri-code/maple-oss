# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Studio exercises synthetic examples separate from the team journal."""

from __future__ import annotations

from typing import Any

from maple.core.result import Result
from maple.llm import ChatMessage, LLMConfig, LLMProvider, LLMResponse, TokenUsage

from ._sdk import Gateway, Knowledge, PromptBook, agent, critic, planner, researcher

_CASES = {
    "Review delivery": "Delivery claims need a parcel ID.",
    "Review billing": "Billing queries need a receipt number.",
    "Review access": "Access requests need an expiry date.",
}


class _Fixture(LLMProvider):
    """Deterministic text transformation with synthetic word-based usage."""

    def complete(
        self,
        messages: list[ChatMessage],
        tools: Any = None,
        temperature: Any = None,
        max_tokens: Any = None,
        stop: Any = None,
    ) -> Result[LLMResponse, dict[str, Any]]:
        request = messages[-1].content
        if tools or not isinstance(request, str):
            raise ValueError
        action, evidence = request.split("\n", 1)
        if action == "Summarize":
            answer = evidence
        elif action == "Plan":
            answer = (
                f"1. Check the requirement. {evidence}\n2. Ask for missing details."
            )
        elif action == "Revise":
            draft, note = evidence.split("\n", 1)
            answer = f"{draft} {note}"
        else:
            raise ValueError
        before, after = len(request.split()), len(answer.split())
        return Result.ok(
            LLMResponse(
                content=answer,
                finish_reason="stop",
                usage=TokenUsage(before, after, before + after),
            )
        )


def preview(goal: str, pattern: str) -> dict[str, Any]:
    """Evaluate one fixed example, without accepting prompts or addresses."""
    if (
        type(goal) is not str
        or goal not in _CASES
        or type(pattern) is not str
        or pattern not in ("researcher", "planner", "critic")
    ):
        raise ValueError("unknown example")
    knowledge = Knowledge()
    for name, sample in _CASES.items():
        knowledge.add("sample-" + name.split()[-1], sample)
    book = PromptBook()
    book.save("turn", "{action}\n{evidence}")
    gateway = Gateway({"offline": lambda: _Fixture(LLMConfig("offline", "studio"))})
    worker = agent(
        pattern, model="offline", gateway=gateway, max_steps=1, max_tokens=96
    )
    trace: list[str] = []
    source = ""
    tokens = steps = 0

    def search(topic: str) -> str:
        nonlocal source
        (hit,) = knowledge.search(topic.split()[-1], limit=1)
        source = hit.citation
        trace.append("Retrieve sample")
        return hit.text

    def generate(evidence: str) -> str:
        nonlocal tokens, steps
        action = {"researcher": "Summarize", "planner": "Plan", "critic": "Revise"}[
            pattern
        ]
        reply = worker.run(book.render("turn", action=action, evidence=evidence))
        if not isinstance(reply.output, str):
            raise ValueError
        tokens += reply.tokens
        steps += reply.steps
        trace.append(action)
        return reply.output

    def review(draft: str) -> str:
        if draft != _CASES[goal]:
            raise ValueError
        trace.append("Check requirement")
        return "Confirm the details before proceeding."

    def check_plan(plan: str) -> str:
        if _CASES[goal] not in plan or not plan.startswith("1.") or "\n2." not in plan:
            raise ValueError
        trace.append("Validate plan")
        return plan

    if pattern == "planner":
        output = planner(generate, check_plan)(search(goal))
    elif pattern == "critic":
        output = critic(search, review, generate)(goal)
    else:
        output = researcher(search, generate)(goal)
    return dict(output=output, source=source, trace=trace, tokens=tokens, steps=steps)
