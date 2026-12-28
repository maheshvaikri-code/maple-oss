"""Private Studio checks. Call only after author authorization."""

from __future__ import annotations

from typing import Any

from maple._http_contract import decode_object
from maple.autonomy.graph import GraphDefinition
from maple.autonomy.tools import Tool
from maple.autonomy.workflow import END
from maple.core.result import Result
from maple.harness.cli import _suite
from maple.harness.runner import HarnessCall, run_harness

_MAX_TEXT = 65536
_MAX_PATH = 64


def _simulate(graph: dict[str, Any], budget: int) -> dict[str, Any]:
    """Model only dispatch order and cost. Never bind a workflow handler."""
    nodes = graph["nodes"]
    if graph.get("required_stages") or len(nodes) > _MAX_PATH:
        return {"error": "Use up to 64 nodes without required boundary stages."}
    path: list[str] = []
    name = graph["entry"]
    while name != END:
        node = nodes[name]
        if name in path or "next" not in node or "subgraph" in node:
            return {
                "error": "Use a single path of next edges without cycles or subgraphs."
            }
        path.append(name)
        name = node["next"]
    if len(path) != len(nodes):
        return {"error": "Connect every node to the entry path."}
    if len(path) > graph.get("max_steps", 100):
        return {"error": "Increase max_steps to cover the whole path."}

    def step() -> Result[str, dict[str, Any]]:
        return Result.ok("visited")

    tools = [Tool(name, "Synthetic step", {"type": "object"}, step) for name in path]
    report = run_harness(
        [HarnessCall(name) for name in path],
        tools=tools,
        allowlist=path,
        costs=dict.fromkeys(path, 1),
        max_calls=_MAX_PATH,
        max_cost=budget,
        timeout_seconds=2,
        expected_tools=path,
        expected_output="visited",
    )
    return {"report": report.to_dict()}


def sandbox(body: dict[str, Any]) -> dict[str, Any]:
    """Check v1 definition syntax, simulate a direct path or run CLI fixtures."""
    if body == {"op": "harness"}:
        return _suite()
    op = body.get("op")
    if op == "evaluate":
        return _evaluate(body)
    if op == "bot":
        return _bot(body)
    text = body.get("text")
    if not isinstance(text, str) or not 1 <= len(text) <= _MAX_TEXT:
        raise ValueError("Invalid sandbox text")
    budget = body.get("budget")
    if op == "simulate" and set(body) == {"op", "text", "budget"}:
        if type(budget) is not int or not 0 <= budget <= _MAX_PATH:
            raise ValueError("Invalid sandbox budget")
    elif op != "graph" or set(body) != {"op", "text"}:
        raise ValueError("Invalid sandbox operation")

    try:
        graph = decode_object(text.encode(), max_depth=36)
    except ValueError:
        return {
            "valid": False,
            "error": "Use one JSON object with unique keys and at most 36 levels.",
        }
    try:
        GraphDefinition(text)
    except ValueError as exc:
        # GraphDefinition emits fixed schema diagnostics for decoded JSON.
        return {"valid": False, "error": str(exc)}
    summary = {
        "valid": True,
        "name": graph["name"],
        "entry": graph["entry"],
        "nodes": len(graph["nodes"]),
    }
    if budget is not None:
        summary.update(_simulate(graph, budget))
    return summary


def _evaluate(body: dict[str, Any]) -> dict[str, Any]:
    from maple.autonomy.evaluation import EvalCase, EvalObservation, EvaluationHarness

    if set(body) != {"op", "expected", "observed", "tools", "actual"}:
        raise ValueError
    for field in ("expected", "observed", "tools", "actual"):
        if not isinstance(body[field], str) or not 1 <= len(body[field]) <= 1024:
            raise ValueError

    def names(value: str) -> tuple[str, ...]:
        import re

        items = tuple(item.strip() for item in value.split(","))
        if len(items) > 32 or any(
            not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", item) for item in items
        ):
            raise ValueError
        return items

    case = EvalCase(
        "studio", None, body["expected"], expected_tool_names=names(body["tools"])
    )
    observation = EvalObservation(body["observed"], names(body["actual"]))
    report = EvaluationHarness(max_cases=1).run([case], lambda _: observation)
    if report.is_err():
        raise ValueError
    result = report.unwrap().results[0]
    return dict(
        passed=result.passed,
        score=result.score,
        checks=[error["errorType"] for error in result.errors],
    )


def _bot(body: dict[str, Any]) -> dict[str, Any]:
    if (
        set(body) != {"op", "question"}
        or not isinstance(body["question"], str)
        or not 1 <= len(body["question"]) <= 512
    ):
        raise ValueError
    try:
        from importlib import import_module

        Bot = import_module("maple_bot.engine").Bot
    except ModuleNotFoundError as exc:
        if exc.name != "maple_bot":
            raise
        return {"available": False}
    return {"available": True, "answer": Bot.load([]).ask(body["question"])}
