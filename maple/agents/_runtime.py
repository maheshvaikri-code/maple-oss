# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in synchronous agents. Hosts own callback safety, deadlines and tenant IDs."""

from __future__ import annotations

import inspect
import re
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence, get_type_hints

from pydantic import BaseModel, ConfigDict, create_model

from maple.agent.config import Config
from maple.autonomy.agent import (
    MAX_OUTPUT_RETRIES,
    AutonomousAgent,
    AutonomousConfig,
    Goal,
)
from maple.autonomy.tools import Tool, ToolRegistry
from maple.core.result import Result
from maple.llm.provider import LLMProvider
from maple.llm.types import (
    ChatMessage,
    LLMConfig,
    LLMResponse,
    TokenUsage,
    ToolCall,
    ToolResult,
)
from maple.operations.quota import Quota

_Label = re.compile(r"[a-zA-Z0-9_.-]{1,64}")
_Factory = Callable[[], LLMProvider]
_Middleware = Callable[[str, object], bool]


def _label(value: str) -> str:
    if type(value) is not str or not _Label.fullmatch(value):
        raise ValueError("invalid agent, model, tool or tenant label")
    return value


def simulated(reply: Callable[[str], str | ToolCall]) -> LLMProvider:
    """Build an offline model from a trusted function of the last text message.

    Synthetic usage counts words in that message and answer. A tool request
    counts as one output unit. These numbers are for tests, never billing.
    """
    if not callable(reply):
        raise ValueError("expected a reply function")

    class Offline(LLMProvider):
        def complete(
            self,
            messages: list[ChatMessage],
            tools: Any = None,
            temperature: Any = None,
            max_tokens: Any = None,
            stop: Any = None,
        ) -> Result[LLMResponse, dict[str, Any]]:
            request = messages[-1].content
            if not isinstance(request, str):
                raise ValueError("expected text")
            value = reply(request)
            if isinstance(value, ToolCall):
                response = LLMResponse(tool_calls=[value], finish_reason="tool_calls")
                after = 1
            elif isinstance(value, str) and value.strip() and len(value) <= 65536:
                response = LLMResponse(content=value, finish_reason="stop")
                after = len(value.split())
            else:
                raise ValueError("invalid simulated reply")
            before = len(request.split())
            response.usage = TokenUsage(before, after, before + after)
            return Result.ok(response)

    return Offline(LLMConfig(provider="offline", model="simulated"))


class Gateway:
    """Bind aliases to trusted zero-argument provider factories at startup."""

    def __init__(self, routes: Mapping[str, _Factory]) -> None:
        if not isinstance(routes, Mapping) or not 1 <= len(routes) <= 64:
            raise ValueError("expected 1–64 routes")
        self._routes = {_label(name): factory for name, factory in routes.items()}
        if not all(callable(factory) for factory in self._routes.values()):
            raise ValueError("invalid provider factory")

    def resolve(self, alias: str) -> _Factory:
        """Resolve an exact alias without constructing or contacting a model."""
        if _label(alias) not in self._routes:
            raise ValueError("unknown model alias")
        return self._routes[alias]


def tool(function: Callable[..., object]) -> Tool:
    """Expose a trusted synchronous function with strict scalar keyword inputs."""
    if (
        not inspect.isfunction(function)
        or inspect.iscoroutinefunction(function)
        or inspect.isgeneratorfunction(function)
        or inspect.isasyncgenfunction(function)
    ):
        raise ValueError("expected a synchronous function")
    name = _label(function.__name__)
    try:
        types = get_type_hints(function)
    except (TypeError, NameError, SyntaxError):
        raise ValueError("unresolved tool annotations") from None
    fields: dict[str, Any] = {}
    for key, arg in inspect.signature(function).parameters.items():
        if (
            arg.kind not in (arg.KEYWORD_ONLY, arg.POSITIONAL_OR_KEYWORD)
            or key.startswith("_")
            or key == "cancellation"
            or types.get(key) not in (int, str, float, bool)
        ):
            raise ValueError("expected typed scalar keyword arguments")
        fields[key] = (types[key], ... if arg.default is arg.empty else arg.default)
    inputs = create_model(
        name + "Input",
        __config__=ConfigDict(
            strict=True, extra="forbid", validate_default=True, allow_inf_nan=False
        ),
        **fields,
    )

    def invoke(**kwargs: Any) -> Result[Any, dict[str, Any]]:
        try:
            return Result.ok(function(**kwargs))
        except Exception:
            return Result.err({"errorType": "TOOL_EXECUTION_ERROR"})

    return Tool(
        name,
        inspect.getdoc(function) or name,
        inputs.model_json_schema(),
        invoke,
        input_model=inputs,
    )


@dataclass(frozen=True)
class Response:
    """Validated output and native per-goal counters."""

    output: str | BaseModel
    tokens: int
    steps: int


@dataclass(frozen=True, repr=False)
class Agent:
    """Each invocation gets fresh native state. Hosts synchronize shared callbacks."""

    _invoke: Callable[[str], Response]

    def run(self, text: str) -> Response:
        """Run a bounded goal. Never propagate host exceptions or provider payloads."""
        if type(text) is not str or len(text) > 65536 or not text.strip():
            raise ValueError("expected nonblank goal up to 65536 characters")
        try:
            return self._invoke(text)
        except Exception:
            raise ValueError("agent run failed") from None


class _Native(AutonomousAgent):
    def _complete_model_once(
        self,
        messages: list[ChatMessage],
        *,
        tools: list[Any] | None,
        goal: Goal,
        step_num: int,
        span: Any = None,
    ) -> Result[LLMResponse, dict[str, Any]]:
        remaining = (
            self.autonomy_config.max_total_tokens or 0
        ) - goal.token_usage.total_tokens
        if remaining <= 0:
            raise ValueError("token budget exhausted")
        result = self.llm.complete(
            messages, tools=tools, max_tokens=min(remaining, self.llm.config.max_tokens)
        )
        if result.is_err():
            return Result.err({"errorType": "PROVIDER_FAILED"})
        reply = LLMProvider._validate_completion_response(result.unwrap())
        usage = reply.usage
        if usage is None or not (
            usage.prompt_tokens or usage.completion_tokens or usage.total_tokens
        ):
            raise ValueError("missing token usage")
        if len(reply.tool_calls) > self.autonomy_config.max_tool_calls_per_step:
            raise ValueError("too many tool calls")
        return result

    def _execute_tool_call(self, tool_call: ToolCall, **kwargs: Any) -> ToolResult:
        result = super()._execute_tool_call(tool_call, **kwargs)
        if result.is_error:
            raise ValueError("tool failed")
        return result


def agent(
    name: str,
    *,
    model: LLMProvider | str,
    instructions: str = "",
    tools: Sequence[Tool] = (),
    middleware: Sequence[_Middleware] = (),
    max_tokens: int = 1024,
    max_steps: int = 8,
    max_output_retries: int = 0,
    output_model: type[BaseModel] | None = None,
    tenant: str = "demo",
    quota: Quota | None = None,
    gateway: Gateway | None = None,
) -> Agent:
    """Bind a provider or gateway alias. Quota charges the full ceiling at admission.

    Middleware must return True before dispatch and after validation (reverse order).
    Direct provider objects are reused. Factories are called once per admitted goal.
    """
    _label(name)
    _label(tenant)
    if isinstance(model, LLMProvider) and gateway is None:

        def factory() -> LLMProvider:
            return model

    elif isinstance(model, str) and isinstance(gateway, Gateway):
        factory = gateway.resolve(model)
    else:
        raise ValueError("expected a provider or registered gateway alias")
    if (
        type(max_steps) is not int
        or not 1 <= max_steps <= 32
        or type(max_output_retries) is not int
        or not 0 <= max_output_retries <= MAX_OUTPUT_RETRIES
        or (max_output_retries and output_model is None)
        or type(max_tokens) is not int
        or not 1 <= max_tokens <= 1_000_000
    ):
        raise ValueError("invalid agent limits")
    if type(instructions) is not str or len(instructions) > 65536:
        raise ValueError("invalid instructions")
    if quota is not None and (
        not isinstance(quota, Quota) or set(quota.limits) != {"tenant"}
    ):
        raise ValueError("expected tenant quota")
    if output_model is not None and (
        not isinstance(output_model, type) or not issubclass(output_model, BaseModel)
    ):
        raise ValueError("expected a Pydantic output model")
    if (
        not isinstance(tools, (list, tuple))
        or len(tools) > 32
        or not all(isinstance(t, Tool) for t in tools)
        or len({_label(t.name) for t in tools}) != len(tools)
    ):
        raise ValueError("expected unique native tools")
    if (
        not isinstance(middleware, (list, tuple))
        or len(middleware) > 16
        or not all(callable(h) for h in middleware)
    ):
        raise ValueError("invalid middleware")
    allowed, hooks = tuple(tools), tuple(middleware)

    def invoke(text: str) -> Response:
        if not all(h("before", text) is True for h in hooks):
            raise ValueError("input denied")
        if quota is not None and quota.consume({"tenant": tenant}, max_tokens):
            raise ValueError("quota exceeded")
        provider = factory()
        if not isinstance(provider, LLMProvider):
            raise ValueError("invalid provider")

        class Bound(_Native):
            @staticmethod
            def _create_provider(
                config: LLMConfig,
            ) -> Result[LLMProvider, dict[str, Any]]:
                return Result.ok(provider)

        native = Bound(
            Config(agent_id=name, broker_url="memory://agents"),
            AutonomousConfig(
                provider.config,
                system_prompt=instructions,
                max_reasoning_steps=max_steps,
                reflection_frequency=max_steps + 1,
                max_total_tokens=max_tokens,
                output_model=output_model,
                max_output_retries=max_output_retries,
            ),
        )
        native.tool_registry = ToolRegistry()
        for item in allowed:
            if native.register_tool(item).is_err():
                raise ValueError("tool registration failed")
        run = native.pursue_goal(text)
        if run.is_err() or run.unwrap().status != "completed":
            raise ValueError("goal failed")
        goal = run.unwrap()
        if not isinstance(goal.result, output_model or str) or (
            isinstance(goal.result, str) and not goal.result.strip()
        ):
            raise ValueError("invalid output")
        reply = Response(
            goal.result, goal.token_usage.total_tokens, len(goal.reasoning_trace)
        )
        if not all(h("after", deepcopy(reply)) is True for h in reversed(hooks)):
            raise ValueError("output denied")
        return reply

    return Agent(invoke)
