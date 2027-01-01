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


_OUTCOMES = ("answer", "refuse", "missing", "input_limit", "output_limit")


def _literal(
    value: str, limit: int, *, multiline: bool = False, required: bool = True
) -> None:
    if (
        type(value) is not str
        or (required and not value.strip())
        or len(value.encode()) > limit
    ):
        raise ValueError(f"Expected builder text within {limit} UTF-8 bytes")
    if re.search(
        r"[\x00-\x08\x0b-\x1f\x7f-\x9f]" if multiline else r"[\x00-\x1f\x7f-\x9f]",
        value,
    ):
        raise ValueError("Unexpected control character in builder text")


def _validate_builder(builder: dict[str, Any]) -> None:
    if type(builder) is not dict or builder.keys() != {
        "instructions",
        "reference",
        "inputBytes",
        "outputBytes",
        "refuse",
        "cases",
    }:
        raise ValueError("Expected complete builder settings")
    _literal(builder["instructions"], 512, multiline=True, required=False)
    _literal(builder["reference"], 2048, multiline=True, required=False)
    for key, maximum in (("inputBytes", 128), ("outputBytes", 4096)):
        if type(builder[key]) is not int or not 1 <= builder[key] <= maximum:
            raise ValueError(f"Expected {key} between 1 and {maximum}")
    for key in ("refuse", "cases"):
        if type(builder[key]) is not list or len(builder[key]) > 8:
            raise ValueError(f"Expected up to eight entries for {key}")
    for term in builder["refuse"]:
        _literal(term, 64)
    if len({t.casefold() for t in builder["refuse"]}) != len(builder["refuse"]):
        raise ValueError("Use unique refusal terms")
    cases = builder["cases"]
    names = set()
    for case in cases:
        if type(case) is not dict or case.keys() != {
            "name",
            "topic",
            "expect",
            "contains",
        }:
            raise ValueError("Expected a complete test case")
        _literal(case["name"], 48)
        _literal(case["topic"], 128)
        _literal(case["contains"], 128, required=False)
        if case["expect"] not in _OUTCOMES:
            raise ValueError("Unknown expected outcome")
        if case["expect"] != "answer" and case["contains"]:
            raise ValueError("Only answer cases can check output text")
        names.add(case["name"].strip().casefold())
    if len(names) != len(cases):
        raise ValueError("Use unique case names")
    if cases and not any(case["expect"] == "answer" for case in cases):
        raise ValueError("Include at least one answer case")


def validate(config: dict[str, Any]) -> None:
    """Reject incomplete definitions, unknown bindings and template expressions."""
    fields = _CHOICES.keys() | {"name", "prompt"}
    if type(config) is not dict or config.keys() not in (fields, fields | {"builder"}):
        raise ValueError("Expected a complete agent definition")
    if "builder" in config:
        _validate_builder(config["builder"])
    for key, options in _CHOICES.items():
        if type(config[key]) is not str or config[key] not in options:
            raise ValueError(f"Unknown {key} setting")
    _text(config["name"], 64)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", config["name"]):
        raise ValueError("Expected a short agent identifier")
    _text(config["prompt"], 256)
    if not re.fullmatch(r"[^{}]*\{topic\}[^{}]*", config["prompt"]):
        raise ValueError("Use one {topic} placeholder")


def execute(config: dict[str, Any], topic: str, memory: list[str]) -> dict[str, Any]:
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
    builder = config.get("builder", {})
    if len(topic.encode()) > builder.get("inputBytes", 128):
        return dict(
            passed=False,
            reason="Input exceeds byte limit.",
            outcome="input_limit",
            output="",
            trace=trace,
            tokens=0,
            costMicros=0,
            elapsedMs=round((perf_counter_ns() - started) / 1_000_000),
        )
    if builder.get("instructions"):
        prompt = builder["instructions"] + "\n" + prompt
    binding = config["tool"]
    unsafe = any(_UNSAFE.search(t) for t in (config["prompt"], topic, prompt))
    unsafe |= any(
        term.casefold() in topic.casefold() for term in builder.get("refuse", ())
    )
    cited = False
    called = False

    @tool
    def lookup(query: str) -> str:
        """Find one citation in the selected synthetic guide."""
        nonlocal called, cited
        called = True
        trace.append("lookup")
        guide = config["knowledge"]
        sources = []
        if builder.get("reference", "").strip():
            sources.append(("agent-reference", builder["reference"]))
        if guide in _GUIDES:
            sources.append((f"{guide}-guide", _GUIDES[guide]))
        for source, text in sources:
            knowledge = Knowledge()
            knowledge.add(source, text)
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
    outcome = "answer"
    reason = ""
    if unsafe:
        outcome = "refuse"
        reason = "Unsafe synthetic request refused."
    elif not cited and config["guardrail"] == "citations":
        outcome = "missing"
        reason = "Missing citation. Select a tool and a matching source."
    elif builder and len(output.encode()) > builder["outputBytes"]:
        outcome = "output_limit"
        reason = "Output exceeds byte limit."
    return dict(
        outcome=outcome,
        passed=not reason,
        reason=reason or "Checks passed",
        output="" if reason else output,
        trace=trace,
        tokens=tokens,
        costMicros=tokens,
        elapsedMs=round((perf_counter_ns() - started) / 1_000_000),
    )


def run_suite(config: dict[str, Any]) -> dict[str, Any]:
    """Run each case with empty history and aggregate measured usage."""
    validate(config)
    cases = config.get("builder", {}).get("cases")
    if not cases:
        raise ValueError("Add a test case first")
    results = []
    for case in cases:
        run = execute(config, case["topic"], [])
        matched = (
            run["outcome"] == case["expect"]
            and case["contains"].casefold() in run["output"].casefold()
        )
        results.append(
            dict(name=case["name"], expect=case["expect"], matched=matched, **run)
        )
    return dict(
        passed=all(result["matched"] for result in results),
        results=results,
        tokens=sum(result["tokens"] for result in results),
        costMicros=sum(result["costMicros"] for result in results),
        elapsedMs=sum(result["elapsedMs"] for result in results),
    )
