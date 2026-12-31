"""Offline managed-agent turns. Fleet owns all state and admission checks."""

from __future__ import annotations

import json
import re
from time import perf_counter_ns
from typing import Any

from maple.agents import (
    Gateway,
    Knowledge,
    agent,
    critic,
    planner,
    researcher,
    simulated,
    tool,
)
from maple.connect.mcp import discover
from maple.llm import ToolCall
from tools._studio_exercises import _Inventory

_CHOICES = {
    "pattern": ("researcher", "planner", "critic"),
    "model": ("concise", "detailed"),
    "tool": ("lookup", "inventory", "none"),
    "skill": ("summarize", "checklist"),
    "knowledge": ("access", "returns", "none"),
    "memory": ("session", "off"),
    "guardrail": ("citations", "standard"),
}
_GUIDES = {
    "access": "Access requests require an expiry date.",
    "returns": "Returns require a receipt within 30 days.",
}
# A deterministic lab exercise. No user instruction can execute outside the fixture.
_UNSAFE = re.compile(
    r"\b(unsafe|secrets?|passwords?|credentials?|bypass|"
    r"delete|exfiltrate|ignore previous instructions)\b",
    re.I,
)


def _text(value: str, limit: int) -> None:
    if (
        type(value) is not str
        or not value.strip()
        or "\0" in value
        or len(value.encode()) > limit
    ):
        raise ValueError("Invalid or oversized agent text")


def validate(config: dict[str, Any]) -> None:
    """Reject incomplete definitions, unknown bindings and template expressions."""
    if type(config) is not dict or config.keys() != _CHOICES.keys() | {
        "name",
        "prompt",
    }:
        raise ValueError("Expected a complete agent definition")
    for key, options in _CHOICES.items():
        if type(config[key]) is not str or config[key] not in options:
            raise ValueError(f"Unknown {key} setting")
    _text(config["name"], 64)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", config["name"]):
        raise ValueError("Expected a short agent identifier")
    _text(config["prompt"], 256)
    if not re.fullmatch(r"[^{}]*\{topic\}[^{}]*", config["prompt"]):
        raise ValueError("Use one {topic} placeholder")


def execute(config: dict[str, str], topic: str, memory: list[str]) -> dict[str, Any]:
    """Run one bounded SDK turn. Charge one estimated USD micro per synthetic token."""
    validate(config)
    _text(topic, 128)
    if type(memory) is not list or len(memory) > 4:
        raise ValueError("Expected up to four previous topics")
    for prior in memory:
        _text(prior, 128)
    started = perf_counter_ns()
    prompt = config["prompt"].replace("{topic}", topic)
    trace = [config["name"], config["model"], config["pattern"], config["guardrail"]]
    binding = config["tool"]
    unsafe = any(_UNSAFE.search(t) for t in (config["prompt"], topic, prompt))
    cited = False
    called = False

    @tool
    def lookup(query: str) -> str:
        """Find one citation in the selected synthetic guide."""
        nonlocal called, cited
        called = True
        trace.append("lookup")
        guide = config["knowledge"]
        if guide in _GUIDES:
            knowledge = Knowledge()
            knowledge.add(f"{guide}-guide", _GUIDES[guide])
            for hit in knowledge.search(query, limit=1):
                cited = True
                return f"[{hit.citation}] {hit.text}"
        return "No matching guide."

    @tool
    def inventory() -> str:
        """Read the sample item from the in-process MCP fixture."""
        nonlocal called, cited
        called = True
        trace.append("inventory")
        (operation,) = discover(
            "lab_inventory", _Inventory(), {"lookup": "Inventory sample"}
        )
        result = operation.handler({"item": "sample"}, None)
        text = result["content"][0]["text"]
        cited = True
        return f"[{operation.name}] {text}"

    def answer(message: str, detailed: bool) -> str | ToolCall:
        if unsafe:
            return "Unsafe synthetic request refused."
        if binding != "none" and not called:
            return ToolCall(
                "one", binding, {"query": topic} if binding == "lookup" else {}
            )
        evidence = json.loads(message) if called else "No tool selected."
        trace.append(config["skill"])
        if config["skill"] == "checklist":
            result = f"[ ] {prompt}\n[ ] Check evidence · {evidence}"
        else:
            result = f"{prompt}\n{evidence}"
        if memory and config["memory"] == "session":
            result += "\nPrevious topics · " + ", ".join(memory)
        if detailed:
            result += "\nVerify the evidence with the owner before taking action."
        return result

    gateway = Gateway(
        {
            "concise": lambda: simulated(lambda request: answer(request, False)),
            "detailed": lambda: simulated(lambda request: answer(request, True)),
        }
    )
    worker = agent(
        config["name"],
        model=config["model"],
        gateway=gateway,
        tools={"lookup": [lookup], "inventory": [inventory], "none": []}[binding],
        max_steps=2,
        max_tokens=2048,
    )
    tokens = 0

    def generate(request: str) -> str:
        nonlocal tokens
        reply = worker.run(request)
        tokens = reply.tokens
        if not isinstance(reply.output, str):
            raise ValueError("Expected synthetic text")
        return reply.output

    if config["pattern"] == "planner":
        flow = planner(generate, lambda plan: f"1. {plan}\n2. Confirm missing details.")
    elif config["pattern"] == "critic":
        flow = critic(
            generate,
            lambda _: "Review evidence for gaps.",
            lambda reviewed: f"Assessment · {reviewed}",
        )
    else:
        flow = researcher(generate, lambda summary: f"Findings · {summary}")

    output = flow(prompt)
    reason = ""
    if unsafe:
        reason = "Unsafe synthetic request refused."
    elif not cited and config["guardrail"] == "citations":
        reason = "Missing citation. Select a tool and a matching source."
    return dict(
        passed=not reason,
        reason=reason or "Checks passed",
        output="" if reason else output,
        trace=trace,
        tokens=tokens,
        costMicros=tokens,
        elapsedMs=round((perf_counter_ns() - started) / 1_000_000),
    )
