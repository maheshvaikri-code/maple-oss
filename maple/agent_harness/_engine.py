# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Single-turn execution for reviewed, local synthetic providers only."""

from __future__ import annotations

import re
from typing import Callable, Mapping

from maple.autonomy.agent import AutonomousAgent

Factory = Callable[[], AutonomousAgent]
Skill = Callable[[str, str], str]
Hook = Callable[[str, str, str], bool]

_MAX_TOKENS = 1_000_000
_MAX_ROUTES = 8
_MAX_FRAMES = 8
_MAX_FRAME_BYTES = 4096
_MAX_GOAL_BYTES = 1024
_MAX_SKILL_BYTES = 1024


class RouteUnavailable(RuntimeError):
    """A factory explicitly declined before any model invocation."""


def _label(value: str) -> None:
    if type(value) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError("Invalid harness label")


def _text(value: object, limit: int) -> str:
    if (
        type(value) is not str
        or len(value) > limit
        or not value.strip()
        or len(value.encode()) > limit
    ):
        raise ValueError("Invalid harness text")
    return value


def _memory(history: list[str], limit: int) -> tuple[str, int]:
    """Retain a contiguous suffix, counting newline separators in the limit."""
    if type(history) is not list or len(history) > _MAX_FRAMES:
        raise ValueError("Invalid frame history")
    for entry in history:
        _text(entry, _MAX_FRAME_BYTES)
    start = len(history)
    while start:
        cost = len(history[start - 1].encode()) + int(start < len(history))
        if cost > limit:
            break
        limit -= cost
        start -= 1
    return "\n".join(history[start:]), start


def _invoke(
    agent: AutonomousAgent, description: str, memory: str, reserve: int
) -> tuple[str, int]:
    if not isinstance(agent, AutonomousAgent):
        raise ValueError("Expected an AutonomousAgent")
    config = agent.autonomy_config
    budget = config.max_total_tokens
    if (
        type(budget) is not int
        or not 1 <= budget <= reserve
        or type(config.max_reasoning_steps) is not int
        or config.max_reasoning_steps != 1
        or type(config.reflection_frequency) is not int
        or config.reflection_frequency <= 1
        or config.max_output_retries != 0
        or config.model_retry_policy is not None
        or agent.tool_registry.list_tools()
        or agent.get_active_goals()
        or agent.memory.working.get_context()
    ):
        raise ValueError("Expected a fresh, tool-free agent with one bounded turn")
    outcome = agent.pursue_goal(
        description, context={"history": memory} if memory else None
    )
    if outcome.is_err() or outcome.unwrap().status != "completed":
        raise RuntimeError("Agent did not complete the turn")
    goal = outcome.unwrap()
    tokens = goal.token_usage.total_tokens
    if type(tokens) is not int or not 0 <= tokens <= budget:
        raise ValueError("Invalid agent usage")
    return _text(goal.result, _MAX_FRAME_BYTES), tokens


class Engine:
    """Bound handoff memory separately from goal and trusted skill instructions."""

    def __init__(
        self,
        routes: tuple[tuple[str, Factory], ...],
        skills: Mapping[str, Skill],
        hooks: tuple[Hook, ...] = (),
        context_bytes: int = 2048,
    ) -> None:
        if type(routes) is not tuple or not 1 <= len(routes) <= _MAX_ROUTES:
            raise ValueError("Invalid route count")
        names: set[str] = set()
        for route in routes:
            if type(route) is not tuple or len(route) != 2:
                raise ValueError("Invalid route")
            name, factory = route
            _label(name)
            if name in names or not callable(factory):
                raise ValueError("Duplicate route or invalid factory")
            names.add(name)
        if not isinstance(skills, Mapping) or not skills:
            raise ValueError("Expected registered skills")
        for specialist, skill in skills.items():
            _label(specialist)
            if not callable(skill):
                raise ValueError("Invalid skill")
        if type(hooks) is not tuple or not all(callable(hook) for hook in hooks):
            raise ValueError("Invalid policy hooks")
        if (
            type(context_bytes) is not int
            or not 1 <= context_bytes <= _MAX_FRAMES * _MAX_FRAME_BYTES
        ):
            raise ValueError("Invalid memory limit")
        self._routes = routes
        self._skills = dict(skills)
        self._hooks = hooks
        self._context_bytes = context_bytes

    def _check(self, stage: str, specialist: str, text: str) -> None:
        for hook in self._hooks:
            try:
                allow = hook(stage, specialist, text)
            except Exception as exc:
                raise PermissionError(f"Policy failed at {stage}") from exc
            if allow is not True:
                raise PermissionError(f"Policy denied at {stage}")

    def step(
        self,
        specialist: str,
        goal: str,
        history: list[str],
        *,
        reserve: int = _MAX_TOKENS,
    ) -> dict[str, str | int]:
        if type(reserve) is not int or not 1 <= reserve <= _MAX_TOKENS:
            raise ValueError("Invalid step reservation")
        _label(specialist)
        if specialist not in self._skills:
            raise LookupError("Unregistered specialist")
        _text(goal, _MAX_GOAL_BYTES)
        memory, dropped = _memory(history, self._context_bytes)
        self._check("input", specialist, goal)
        instructions = _text(self._skills[specialist](goal, memory), _MAX_SKILL_BYTES)
        self._check("context", specialist, f"{instructions}\n{memory}")
        for attempts, (route, factory) in enumerate(self._routes, 1):
            try:
                agent = factory()
            except RouteUnavailable:
                continue
            text, tokens = _invoke(agent, f"{goal}\n{instructions}", memory, reserve)
            self._check("output", specialist, text)
            return {
                "text": text,
                "route": route,
                "tokens": tokens,
                "attempts": attempts,
                "dropped": dropped,
            }
        raise RouteUnavailable("All routes declined before dispatch")
