"""Private durable handbook nodes. Only the evaluator may request a rewrite."""

from collections.abc import Callable
from typing import Any

from tools import _workspace_agents as agents
from tools import _workspace_answer as answer
from tools._workspace_agui import _identifier, _question
from tools._workspace_pg import _role, _tenant
from tools._workspace_state import _MAX_RUNS, _validate_runs

_FIELDS = {"tenant", "actor", "thread", "run", "parent", "question", "history", "model"}
_Handler = Callable[[Any, dict[str, Any], str], object]


def _routing(payload: Any, tenant: str, model: str | None) -> dict[str, Any]:
    # Rebuild the small deterministic handoff to reject mismatched prior outputs.
    if not isinstance(payload, dict) or payload.keys() != _FIELDS:
        raise ValueError("invalid workspace input")
    if (
        payload["tenant"] != tenant
        or payload["model"] != model
        or _role(payload["actor"]) != "author"
    ):
        raise PermissionError("invalid workspace binding")
    _identifier(payload["thread"])
    run = _identifier(payload["run"])
    question = _question(payload["question"])
    history = payload["history"]
    if not isinstance(history, list) or len(history) >= _MAX_RUNS:
        raise ValueError("invalid history")
    _validate_runs(history, {run})
    if payload["parent"] != (history[-1]["runId"] if history else None):
        raise ValueError("invalid parent")
    tokens = agents._tokens(
        question, *(r[k] for r in history for k in ("question", "draft", "source"))
    )
    route = agents._route(question, history, "", None)
    return dict(query=route.query, tokens=tokens, tool=route.tool)


def _evaluate(
    payload: dict[str, Any],
    routing: dict[str, Any],
    evidence: agents._Evidence,
    model: str | None,
) -> dict[str, Any]:
    route = agents._Route(routing["tool"], routing["query"])
    tokens = agents._tokens(route.query, evidence.text, evidence.source)
    passed = agents._grounded(route, evidence)
    if evidence.source and not passed:
        raise ValueError("untrusted handbook citation")
    steps = [
        dict(agent="router", detail=route.tool, tokens=routing["tokens"], passed=True),
        dict(
            agent="researcher",
            detail="Evidence lookup",
            tokens=agents._tokens(route.query),
            passed=bool(evidence.source),
        ),
        dict(agent="evaluator", detail="Grounding check", tokens=tokens, passed=passed),
    ]
    stats: dict[str, Any] = dict(
        latencyMs=0,
        promptTokens=None,
        completionTokens=None,
        costNusd=None,
        model=False,
    )
    draft, source = "No matching evidence found.", ""
    if passed:
        draft, source = evidence.text, evidence.source
    if passed and model is not None:
        data = answer._request(
            _question(payload["question"]), payload["history"][-3:], draft, model
        )
        if not isinstance(data, dict) or data.get("model") != model or "error" in data:
            raise ValueError("invalid model reply")
        draft = answer._text(data)
        prompt, completion, cost = answer._usage(data.get("usage"), (100, 300))
        stats.update(
            model=True,
            modelId=model,
            promptTokens=prompt,
            completionTokens=completion,
            costNusd=cost,
        )
        notice = "rewrite unverified by evaluator"
        source = f"{source} · Local Qwen ({model}) · {notice}"
        steps[-1]["detail"] = f"Grounded handbook evidence · {notice}"
    return dict(draft=draft, source=source, steps=steps, stats=stats)


def handlers(tenant: str, model: str | None) -> dict[str, _Handler]:
    """Bind the three specialists to the worker's tenant and model policy."""
    _tenant(tenant)
    if model not in (None, *answer.MODELS):
        raise ValueError("invalid model configuration")

    def router(payload: Any, prior: dict[str, Any], _: str) -> object:
        if prior != {}:
            raise ValueError("unexpected router input")
        return _routing(payload, tenant, model)

    def researcher(payload: Any, prior: dict[str, Any], _: str) -> object:
        route = _routing(payload, tenant, model)
        if prior != {"router": route}:
            raise ValueError("invalid routing handoff")
        evidence = agents._research(
            agents._Route(route["tool"], route["query"]), tenant, payload["actor"], None
        )
        return dict(route=route, text=evidence.text, source=evidence.source)

    def evaluator(payload: Any, prior: dict[str, Any], _: str) -> object:
        route = _routing(payload, tenant, model)
        result = prior.get("researcher") if isinstance(prior, dict) else None
        if (
            not isinstance(result, dict)
            or prior.keys() != {"researcher"}
            or result.keys() != {"route", "text", "source"}
            or result["route"] != route
            or not isinstance(result["text"], str)
            or not isinstance(result["source"], str)
        ):
            raise ValueError("invalid research handoff")
        evidence = agents._Evidence(result["text"], result["source"])
        return _evaluate(payload, route, evidence, model)

    return dict(router=router, researcher=researcher, evaluator=evaluator)
