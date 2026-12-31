# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Studio exercises synthetic examples separate from the team journal."""

from __future__ import annotations

from typing import Any

from . import (
    Gateway,
    Knowledge,
    PromptBook,
    agent,
    critic,
    planner,
    researcher,
    simulated,
)

_CASES = {
    "Review delivery": "Delivery claims need a parcel ID.",
    "Review billing": "Billing queries need a receipt number.",
    "Review access": "Access requests need an expiry date.",
}


def _answer(request: str) -> str:
    action, evidence = request.split("\n", 1)
    if action == "Summarize":
        return evidence
    if action == "Plan":
        return f"1. Check the requirement. {evidence}\n2. Ask for missing details."
    if action == "Revise":
        draft, note = evidence.split("\n", 1)
        return f"{draft} {note}"
    raise ValueError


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
    gateway = Gateway({"offline": lambda: simulated(_answer)})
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
