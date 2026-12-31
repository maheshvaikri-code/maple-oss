"""Synthetic, offline Studio agent lab. The host serializes each private lab."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from maple.agents import (
    Gateway,
    Knowledge,
    Memory,
    PromptBook,
    Response,
    agent,
    critic,
    planner,
    researcher,
    simulated,
    tool,
)
from maple.llm import ToolCall

_FIELDS = {
    "configure": {"name", "model", "pattern", "tool"},
    "prompt": {"template"},
    "rollback": {"revision"},
    "ingest": {"source", "text", "format"},
    "search": {"query"},
    "remember": {"text"},
    "recall": {"query"},
    "run": {"topic"},
}
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MODELS = ("concise", "detailed")
_TOKENS = 2048


def _validate(op: str, fields: dict[str, Any]) -> None:
    if (
        type(op) is not str
        or type(fields) is not dict
        or fields.keys() != _FIELDS.get(op)
    ):
        raise ValueError("Unknown operation or fields")
    if op == "rollback":
        if type(fields["revision"]) is not int:
            raise ValueError("Expected an integer revision")
        return
    for key, value in fields.items():
        limit = {"template": 256, "text": 4096 if op == "ingest" else 512}.get(key, 128)
        if (
            type(value) is not str
            or len(value) > limit
            or not value.strip()
            or "\x00" in value
            or len(value.encode()) > limit
        ):
            raise ValueError("Invalid or oversized lab text")
        if key in ("name", "source") and not _LABEL.fullmatch(value):
            raise ValueError("Expected a short identifier")
    if op == "configure" and (
        fields["model"] not in _MODELS
        or fields["pattern"] not in ("researcher", "planner", "critic")
        or fields["tool"] not in ("enabled", "disabled")
    ):
        raise ValueError("Unknown lab setting")
    if op == "prompt" and not re.fullmatch(
        r"[^{}]*\{topic\}[^{}]*", fields["template"]
    ):
        raise ValueError("Enter a template with one {topic} field")


def _guard(stage: str, value: object) -> bool:
    if stage == "before":
        return isinstance(value, str) and len(value.encode()) <= 384
    return (
        stage == "after"
        and isinstance(value, Response)
        and isinstance(value.output, str)
        and len(value.output) <= 2048
        and 0 < value.tokens <= _TOKENS
    )


class Intelligence:
    """One disposable workspace. Only session notes survive reopening its root."""

    def __init__(self, root: Path) -> None:
        root.mkdir(mode=0o700, exist_ok=True)
        self._memory = Memory(root / "session.sqlite", tenant="studio", session="lab")
        self._config = dict(
            name="Scout", model="concise", pattern="researcher", tool="enabled"
        )
        self._prompts = PromptBook()
        self._prompts.save("turn", "Review {topic}")
        self._knowledge = Knowledge()
        self._knowledge.add("access-guide", "Access requests require an expiry date.")
        self._sources = ["access-guide"]

    def snapshot(self) -> dict[str, Any]:
        return dict(
            config=self._config.copy(),
            prompts=list(self._prompts.history("turn")),
            active=self._prompts.active("turn"),
            sources=self._sources.copy(),
            memory=list(self._memory.history()),
            tools=["lookup"] if self._config["tool"] == "enabled" else [],
            models=list(_MODELS),
            guardrails=[
                "Offline only",
                "One optional lookup",
                f"{_TOKENS} synthetic tokens",
            ],
        )

    def apply(self, op: str, fields: dict[str, Any]) -> dict[str, Any]:
        _validate(op, fields)
        if op == "configure":
            self._config = fields.copy()
        elif op == "prompt":
            self._prompts.save("turn", fields["template"])
        elif op == "rollback":
            self._prompts.rollback("turn", fields["revision"])
        elif op == "ingest":
            source = fields["source"]
            if source in self._sources or len(self._sources) >= 16:
                raise ValueError("Expected a unique source within the 16-source limit")
            self._knowledge.add(source, fields["text"], format=fields["format"])
            self._sources.append(source)
        elif op == "search":
            return {
                "hits": [asdict(hit) for hit in self._knowledge.search(fields["query"])]
            }
        elif op == "remember":
            self._memory.remember(fields["text"])
        elif op == "recall":
            return {"memory": list(self._memory.recall(fields["query"]))}
        elif op == "run":
            return self._run(fields["topic"])
        return self.snapshot()

    def _run(self, topic: str) -> dict[str, Any]:
        config = self._config
        enabled = config["tool"] == "enabled"
        prompt = self._prompts.render("turn", topic=topic)
        trace = [
            f"Agent {config['name']}",
            config["model"],
            config["pattern"],
            f"Prompt {self._prompts.active('turn')}",
        ]
        sources: list[str] = []
        retrieved = False

        @tool
        def lookup(query: str) -> str:
            """Retrieve one local document and one session note."""
            nonlocal retrieved
            retrieved = True
            trace.append("lookup")
            evidence = []
            for hit in self._knowledge.search(query, limit=1):
                sources.append(hit.citation)
                evidence.append(f"[{hit.citation}] {hit.text[:384]}")
            for note in self._memory.recall(query, limit=1):
                evidence.append(f"[Session] {note}")
            return "\n".join(evidence) or "No matching evidence."

        input_units = 0

        def answer(message: str, detailed: bool) -> str | ToolCall:
            nonlocal input_units
            input_units += len(message.split())
            if enabled and not retrieved:
                return ToolCall("one", "lookup", {"query": topic})
            evidence = json.loads(message) if enabled else "Lookup disabled."
            result = f"{config['name']} · {prompt}\n{evidence}"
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
            tools=[lookup] if enabled else [],
            middleware=[_guard],
            max_steps=2,
            max_tokens=_TOKENS,
        )
        tokens = steps = 0

        def generate(request: str) -> str:
            nonlocal tokens, steps
            reply = worker.run(request)
            if not isinstance(reply.output, str):
                raise ValueError("Expected a synthetic text response")
            tokens, steps = reply.tokens, reply.steps
            return reply.output

        pattern = config["pattern"]
        if pattern == "planner":
            flow = planner(
                generate, lambda plan: f"1. {plan}\n2. Confirm missing details."
            )
        elif pattern == "critic":
            flow = critic(
                generate,
                lambda draft: (
                    "Check the cited evidence."
                    if sources
                    else "Check for missing evidence."
                ),
                lambda reviewed: f"Review · {reviewed}",
            )
        else:
            flow = researcher(generate, lambda result: f"Evidence · {result}")
        output = flow(prompt)
        return dict(
            output=output,
            trace=trace,
            tokens=tokens,
            inputUnits=input_units,
            steps=steps,
            sources=sources,
        )
