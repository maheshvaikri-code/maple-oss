# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Synthetic specialists with fixed, offline artifact processing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from maple.agent.config import Config
from maple.autonomy.agent import AutonomousAgent, AutonomousConfig
from maple.autonomy.tools import ToolRegistry
from maple.core.result import Result
from maple.llm.provider import LLMProvider
from maple.llm.types import ChatMessage, LLMConfig, LLMResponse, TokenUsage

from ._host import AgentHarness

GRANTS = {
    "alice": ("red", "alice", "runner"),
    "robin": ("red", "robin", "reviewer"),
    "bob": ("blue", "bob", "runner"),
    "jules": ("blue", "jules", "reviewer"),
}
ARTICLES = {
    "Review delivery": "Compare the tracking reference with the dispatch log.",
    "Review billing": "Match the invoice total against the purchase order.",
    "Review access": "Check the requested permission against the assigned role.",
}


def _count(operation: str, data: bytes) -> int:
    """Only reviewed wc operations on a private, capped input. No shell."""
    if type(operation) is not str or operation not in ("words", "bytes"):
        raise ValueError("unknown operation")
    if type(data) is not bytes or not 1 <= len(data) <= 4096:
        raise ValueError("invalid artifact")
    with TemporaryDirectory(prefix="maple-turn-") as work:
        artifact = Path(work) / "input"
        with artifact.open("xb") as stream:
            stream.write(data)
        with artifact.open("rb") as source:
            count = subprocess.run(
                ["/usr/bin/wc", "-w" if operation == "words" else "-c"],
                stdin=source,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=work,
                env={"LC_ALL": "C"},
                close_fds=True,
                timeout=2,
                check=True,
            )
        return int(count.stdout)


class _Offline(LLMProvider):
    """Predictable task responses. Token counts are synthetic."""

    def complete(
        self,
        messages: list[ChatMessage],
        tools: Any = None,
        temperature: Any = None,
        max_tokens: Any = None,
        stop: Any = None,
    ) -> Result[LLMResponse, dict[str, Any]]:
        prompt = messages[-1].content
        if not isinstance(prompt, str) or tools:
            raise ValueError("unexpected model input")
        goal, instructions = prompt.split("\n", 1)
        article = ARTICLES[goal]
        if instructions == "Retrieve the policy.":
            answer = article
        elif instructions == "Verify the policy." and any(
            article in str(message.content) for message in messages[:-1]
        ):
            words = _count("words", article.encode())
            answer = f"Policy verified ({words} words). Request independent sign-off."
        else:
            raise ValueError("missing handoff")
        usage = TokenUsage(24, 12, 36)
        return Result.ok(LLMResponse(content=answer, usage=usage, finish_reason="stop"))


class _Specialist(AutonomousAgent):
    @staticmethod
    def _create_provider(config: LLMConfig) -> Result[LLMProvider, dict]:
        return Result.ok(_Offline(config))


def specialist() -> AutonomousAgent:
    agent = _Specialist(
        Config(agent_id="specialist", broker_url="memory://lab"),
        AutonomousConfig(
            LLMConfig(provider="offline", model="fixture"),
            max_total_tokens=128,
            max_reasoning_steps=1,
        ),
    )
    agent.tool_registry = ToolRegistry()
    return agent


def lab(path: Path) -> AgentHarness:
    return AgentHarness(
        path,
        version="lab-v1",
        grants=GRANTS,
        routes=(("offline", specialist),),
        skills={
            "research": lambda *_: "Retrieve the policy.",
            "review": lambda *_: "Verify the policy.",
        },
        hooks=(lambda stage, name, text: stage != "input" or text in ARTICLES,),
        team=("research", "review"),
    )
