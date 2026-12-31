# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""One deterministic procurement turn. The journal owns claims and persistence."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from typing import Any

from maple.agent.config import Config
from maple.autonomy.agent import AutonomousAgent, AutonomousConfig
from maple.autonomy.tools import ToolRegistry
from maple.core.result import Result
from maple.llm.provider import LLMProvider
from maple.llm.types import ChatMessage, LLMConfig, LLMResponse, TokenUsage

from ._engine import Engine
from ._lab import _count
from ._mission_tools import delegate, recover
from ._mission_worker import QUOTES, analyze

_PLAN = "Interpret purchasing constraints"
_RECOVER = "Recover missing quote via MCP"
_RANK = "Rank eligible suppliers"
_VERIFY = "Evaluate recommendation and citations"
_RESTORE = "Restore citations from source files"
_RATES = {_RESTORE: 32, _PLAN: 32, _RECOVER: 32, _RANK: 96, _VERIFY: 48}
_NO_AWARD = "No qualifying supplier"


def _score(strategy: str, price: int, days: int) -> tuple[int, int]:
    if strategy == "fastest":
        return days, price
    if strategy == "lowest_cost":
        return price, days
    if strategy == "balanced":
        return price + 40 * days, price
    raise ValueError("Invalid strategy")


class _Ranker(LLMProvider):
    def complete(
        self,
        messages: list[ChatMessage],
        tools: Any = None,
        temperature: Any = None,
        max_tokens: Any = None,
        stop: Any = None,
    ) -> Result[LLMResponse, dict[str, Any]]:
        prompt = messages[-1].content
        if tools or not isinstance(prompt, str):
            raise ValueError("Invalid ranking profile")
        strategy, frame = prompt.split("\n", 1)
        offers = json.loads(frame)
        answer = min(
            offers, key=lambda name: _score(strategy, *offers[name]), default=_NO_AWARD
        )
        return Result.ok(
            LLMResponse(
                content=answer, usage=TokenUsage(80, 16, 96), finish_reason="stop"
            )
        )


class _Analyst(AutonomousAgent):
    @staticmethod
    def _create_provider(config: LLMConfig) -> Result[LLMProvider, dict]:
        return Result.ok(_Ranker(config))


def _profile() -> AutonomousAgent:
    agent = _Analyst(
        Config(agent_id="ranker", broker_url="memory://lab"),
        AutonomousConfig(
            LLMConfig(provider="offline", model="procurement-v1"),
            max_total_tokens=_RATES[_RANK],
            max_reasoning_steps=1,
        ),
    )
    agent.tool_registry = ToolRegistry()
    return agent


def _file(name: str) -> str:
    if name not in QUOTES:
        raise ValueError("Unknown supplier")
    return name.lower() + ".txt"


def _constraints(goal: str, config: dict[str, Any]) -> dict[str, Any]:
    text = goal.lower()
    cost = config["maxCost"]
    days = config["maxDays"]
    for value in re.findall(
        r"(?:\$\s*|\b(?:budget|usd|under|max cost)\s*[:=]?\s*\$?\s*)"
        r"(\d[\d,]*)(?!\d)(?![ -]*days?\b)",
        text,
    ):
        cost = min(cost, int(value.replace(",", "")))
    for value in re.findall(r"\b(\d+)[ -]*days?\b", text):
        days = min(days, int(value))
    strategy = config["strategy"]
    if re.search(r"\b(fastest|quickest)\b", text):
        strategy = "fastest"
    elif re.search(r"\b(cheapest|lowest[ _-]cost)\b", text):
        strategy = "lowest_cost"
    excluded = set()
    for group in re.findall(
        r"\b(?:exclude|excluding|avoid|without|skip)\b\s*:?\s*"
        r"((?:atlas|beacon|cedar)(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+)"
        r"(?:atlas|beacon|cedar))*)\b",
        text,
    ):
        excluded.update(re.findall(r"atlas|beacon|cedar", group))
    return {
        "cost": cost,
        "days": days,
        "strategy": strategy,
        "names": [name for name in QUOTES if name.lower() not in excluded],
    }


def _rank(work: dict[str, Any], limit: int) -> int:
    files = work["files"]
    rules = work["rules"]
    sources = [files[_file(name)] for name in rules["names"]]
    offers = {}
    for source in sources:
        name, price, lead, status = source.split(" | ")
        if status == "eligible":
            offers[name] = [int(price.split()[1]), int(lead.split()[0])]
    # The last frame pins all essential evidence across whole-entry compaction.
    frame = json.dumps(offers, separators=(",", ":"))
    strategy: str = rules["strategy"]

    def policy(stage: str, skill: str, text: str) -> bool:
        if stage == "input":
            return text == strategy
        if stage == "context":
            return text.startswith(frame + "\n") and text.endswith(frame)
        return text in offers if offers else text == _NO_AWARD

    engine = Engine(
        (("offline_v1", _profile),),
        {"rank": lambda goal, memory: memory.splitlines()[-1]},
        hooks=(policy,),
        context_bytes=limit,
    )
    result = engine.step("rank", strategy, sources + [frame], reserve=_RATES[_RANK])
    if result["tokens"] != _RATES[_RANK]:
        raise ValueError("Unexpected usage")
    work["decision"] = result["text"]
    return int(result["dropped"])


def _report(work: dict[str, Any], dropped: int = 0) -> str:
    rules = work["rules"]
    strategy = {
        "balanced": "cost plus USD 40 per day",
        "lowest_cost": "lowest cost",
        "fastest": "fastest delivery",
    }[rules["strategy"]]
    rows = [
        f"# Recommendation — {work['decision']}",
        f"Limits • USD {rules['cost']} · {rules['days']} days",
        f"Ranking • {strategy}",
        "",
        "## Evidence",
    ]
    for name in rules["names"][dropped:]:
        path = _file(name)
        rows.append(f"- {work['files'][path]} [{path}]")
    if not rules["names"]:
        rows.append("All suppliers excluded by goal.")
    return "\n".join(rows)


def _verify(work: dict[str, Any], tools: bool) -> bool:
    rules = work["rules"]
    files = work["files"]
    report = files["recommendation.md"]
    quotes = rules.get("quotes", QUOTES)
    eligible = [
        name
        for name in rules["names"]
        if quotes[name][0] <= rules["cost"] and quotes[name][1] <= rules["days"]
    ]
    winner = min(
        eligible,
        key=lambda name: _score(rules["strategy"], *quotes[name]),
        default=_NO_AWARD,
    )
    checks = {
        "All citations resolve to verified quotes": all(
            files.get(_file(name))
            == analyze(name, "custom", rules["cost"], rules["days"], list(quotes[name]))
            and f"[{_file(name)}]" in report
            for name in rules["names"]
        ),
        "Decision matches eligible ranking": winner == work["decision"],
        "Report matches decision and evidence": report == _report(work),
    }
    if tools and all(checks.values()):
        size = _count("bytes", report.encode())
        checks["Sandbox byte count matches report"] = size == len(report.encode())
        files["receipt.txt"] = (
            files.get("receipt.txt", "") + f"wc -c · recommendation.md · {size} bytes\n"
        )
    work["checks"] = [
        {"name": name, "passed": passed} for name, passed in checks.items()
    ]
    return all(checks.values())


def _task(name: str) -> dict[str, str]:
    return {"name": name, "status": "pending"}


def advance(run: dict[str, Any]) -> dict[str, Any]:
    """Advance a claimed, validated snapshot. Unknown effects propagate for hold."""
    if run["status"] != "queued":
        raise ValueError("Expected queued snapshot")
    config = run["config"]
    work = deepcopy(run["work"]) or {
        "plan": [_task(_PLAN)],
        "checks": [],
        "files": {},
        "summary": "",
    }
    plan = work["plan"]
    files = work["files"]
    events = []

    def emit(kind: str, message: str) -> None:
        events.append({"kind": kind, "message": message})

    def finish(status: str, message: str, tokens: int) -> dict[str, Any]:
        work["summary"] = message
        emit("resource", f"{tokens} synthetic tokens · {tokens} microUSD")
        return {"work": work, "status": status, "tokens": tokens, "events": events}

    pending = [item for item in plan if item["status"] == "pending"]
    task = pending[0]
    name = task["name"]
    batch = [item for item in pending if item["name"].startswith("Check ")][
        : config["workers"]
    ]
    charge = _RATES[name] if name in _RATES else 24 * len(batch)
    if (
        run["turns"] >= config["maxSteps"]
        or run["spent"] + charge > config["tokenLimit"]
    ):
        task["status"] = "failed"
        emit("limit", "Turn or token budget exhausted before dispatch.")
        return finish("failed", "Insufficient budget for next turn.", 0)

    if name == _PLAN:
        rules = _constraints(run["goal"], config)
        if config["dataset"] == "custom":
            rules["quotes"] = config["quotes"]
            files["quotes.json"] = json.dumps(config["quotes"], sort_keys=True)
        work["rules"] = rules
        plan.extend(_task(f"Check {supplier}") for supplier in rules["names"])
        plan.extend([_task(_RANK), _task(_VERIFY)])
        emit(
            "plan",
            f"{len(rules['names'])} quote checks · {rules['strategy']} · "
            f"USD {rules['cost']} · {rules['days']} days",
        )
    elif name == _RECOVER:
        if not config["tools"]:
            task["status"] = "failed"
            emit("policy", "MCP access denied by profile.")
            return finish("failed", "Missing evidence requires tools.", 0)
        rules = work["rules"]
        if config.get("reviewTools") and work.pop("archiveGrant", None) is not True:
            raise PermissionError("Missing archive approval")
        quote, receipt = recover()
        evidence = analyze("Beacon", "standard", rules["cost"], rules["days"])
        if not evidence.startswith(quote + " | "):
            raise ValueError("Archive mismatch")
        files["beacon.txt"] = evidence
        files["receipt.txt"] = f"archive.quote · {receipt} · {quote}\n"
        emit("tool", f"MCP archive.quote verified · {receipt}")
    elif name == _RANK:
        dropped = _rank(work, config["contextBytes"])
        files["recommendation.md"] = _report(work, dropped)
        work["dropped"] = dropped
        emit(
            "context",
            f"{dropped} older frames compacted · {config['contextBytes']} byte window",
        )
        emit("skill", "Offline ranker v1 produced a draft recommendation.")
    elif name == _RESTORE:
        files["recommendation.md"] = _report(work)
        work["dropped"] = 0
        emit("skill", "Rebuilt citations from the private quote files.")
    elif name == _VERIFY:
        ok = _verify(work, config["tools"])
        emit(
            "evaluation",
            f"{sum(c['passed'] for c in work['checks'])}/"
            f"{len(work['checks'])} checks passed.",
        )
        if ok and config["tools"]:
            emit("tool", "Sandbox wc -c receipt recorded.")
        if not ok and work["dropped"] and not work["checks"][0]["passed"]:
            # Only repair missing citations. Never replay a tool or analyst call.
            plan.extend([_task(_RESTORE), _task(_VERIFY)])
            emit(
                "replan",
                "A compacted draft lacks citations. Retrieve evidence and recheck.",
            )
        else:
            task["status"] = "done" if ok else "failed"
            return finish(
                "review" if ok else "failed",
                "Awaiting independent review." if ok else "Evaluation failed.",
                charge,
            )
    else:
        rules = work["rules"]
        suppliers = [item["name"].split()[1] for item in batch]
        results = delegate(
            suppliers,
            config["dataset"],
            rules["cost"],
            rules["days"],
            rules.get("quotes"),
        )
        for item, supplier in zip(batch, suppliers):
            pid, correlation, result = results[supplier]
            item["status"] = "done"
            emit(
                "worker",
                f"Analyst {pid} · {supplier} · catalog checked · {correlation}",
            )
            if result == "missing":
                plan.insert(len(plan) - 2, _task(_RECOVER))
                emit("replan", "Quote missing. Added archive lookup before ranking.")
            else:
                files[_file(supplier)] = result
    task["status"] = "done"
    if (
        run["turns"] + 1 >= config["maxSteps"]
        or run["spent"] + charge >= config["tokenLimit"]
    ):
        emit("limit", "Run budget exhausted.")
        return finish("failed", "Budget exhausted before evaluation.", charge)
    if (
        config.get("reviewTools")
        and config["tools"]
        and next(item["name"] for item in plan if item["status"] == "pending")
        == _RECOVER
    ):
        emit("permission", "Requested a read of the synthetic Beacon quote.")
        return finish(
            "permission",
            "Reviewer permission required for local MCP archive.quote (Beacon).",
            charge,
        )
    completed = sum(item["status"] == "done" for item in plan)
    return finish("queued", f"{completed} of {len(plan)} tasks complete.", charge)
