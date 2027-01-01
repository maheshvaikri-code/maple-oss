"""Integrated local runs with no accounts, model endpoints or writes outside tmp."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from maple.agent_harness._lab import ARTICLES
from maple.agents import (
    Knowledge,
    Memory,
    PromptBook,
    agent,
    simulated,
    supervisor,
    tool,
)
from maple.agents._demo import preview
from maple.llm import ToolCall


@pytest.mark.parametrize("goal", ARTICLES)
@pytest.mark.parametrize("pattern", ["researcher", "planner", "critic"])
def test_preview_matrix(goal: str, pattern: str) -> None:
    example = preview(goal, pattern)
    assert example["source"] == "sample-" + goal.split()[-1] + "#1"
    assert goal.split()[-1].title() in example["output"]
    assert example["steps"] == 1 and 0 < example["tokens"] <= 96
    assert (
        example["trace"]
        == {
            "planner": ["Retrieve sample", "Plan", "Validate plan"],
            "researcher": ["Retrieve sample", "Summarize"],
            "critic": ["Retrieve sample", "Check requirement", "Revise"],
        }[pattern]
    )
    assert all(value not in str(example) for value in ARTICLES.values())
    assert preview(goal, pattern) == example


def test_isolated_concurrent_previews() -> None:
    cases = list(ARTICLES) * 8
    with ThreadPoolExecutor(4) as workers:
        results = list(workers.map(lambda g: preview(g, "planner"), cases))
    assert [r["source"] for r in results] == [
        "sample-" + goal.split()[-1] + "#1" for goal in cases
    ]


def test_retrieve_route_and_reopen(tmp_path: Path) -> None:
    path = tmp_path / "memory.sqlite"
    kb = Knowledge()
    kb.add("approved", "Billing review", metadata={"scope": "demo"})
    prompts = PromptBook()
    prompts.save("query", "Review {subject}")
    route = supervisor(
        lambda goal: "billing",
        {"billing": lambda goal: str(preview(goal, "researcher")["output"])},
    )
    (hit,) = kb.search("billing", metadata={"scope": "demo"})
    result = route(prompts.render("query", subject=hit.text.split()[0].lower()))
    Memory(path, tenant="a", session="one").remember(result)
    assert Memory(path, tenant="a", session="one").recall("billing") == (result,)
    assert Memory(path, tenant="b", session="one").history() == ()


def test_opt_in_tool_example() -> None:
    import maple.agent

    @tool
    def stock(sku: str) -> int:
        """Look up a synthetic stock count."""
        return {"demo": 42}[sku]

    def reply(message: str) -> str | ToolCall:
        if message == "Check stock":
            return ToolCall("one", "stock", {"sku": "demo"})
        return "Available " + message

    worker = agent("inventory", model=simulated(reply), tools=[stock])
    for _ in range(2):
        response = worker.run("Check stock")
        assert (response.output, response.steps, response.tokens) == (
            "Available 42",
            2,
            6,
        )
    assert maple.agent.__name__ == "maple.agent"


def test_simulated_rejects_invalid_response() -> None:
    for invalid in ("", " " * 10, "x" * 65537):
        with pytest.raises(ValueError):
            agent("sample", model=simulated(lambda _: invalid)).run("check")
