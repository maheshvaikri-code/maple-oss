# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Reusable compositions of trusted synchronous text stages.

Callbacks own deadlines and side effects. Concurrent use requires thread-safe
callbacks. Parallel peers finish before return, even on failure. No retries.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Union

from maple.core.result import Result

# Result is invariant. Stages may use any error type, which stays opaque.
Stage = Callable[[str], Union[str, Result[str, Any]]]
_MAX_CALLS = 32
_MAX_WORKERS = 8
_MAX_DEPTH = 8
_MAX_CHARS = 65536


def _text(value: object) -> str:
    if not isinstance(value, str) or len(value) > _MAX_CHARS:
        raise ValueError(f"expected text of at most {_MAX_CHARS} characters")
    return value


def _invoke(stage: Stage, goal: str) -> str:
    output = stage(goal)
    if isinstance(output, Result):
        if output.is_err():
            raise ValueError("stage failed")
        output = output.unwrap()
    return _text(output)


@dataclass(frozen=True)
class _Flow:
    action: Callable[[str], str]
    calls: int
    workers: int
    depth: int

    def run(self, goal: str) -> str:
        return _text(self.action(_text(goal)))

    __call__ = run


def _compose(
    action: Callable[[str], str],
    *stages: Callable[[str], object],
    workers: int = 0,
) -> _Flow:
    # Account for all branches up front, including repeated uses of a subflow.
    if not 1 <= len(stages) <= _MAX_CALLS or not all(map(callable, stages)):
        raise ValueError(f"expected 1 to {_MAX_CALLS} callable stages")
    nested = [stage for stage in stages if isinstance(stage, _Flow)]
    calls = len(stages) + sum(flow.calls - 1 for flow in nested)
    workers += sum(flow.workers for flow in nested)
    depth = 1 + max((flow.depth for flow in nested), default=0)
    if calls > _MAX_CALLS or workers > _MAX_WORKERS or depth > _MAX_DEPTH:
        raise ValueError("composition exceeds call, worker or nesting limit")
    return _Flow(action, calls, workers, depth)


def serial(*stages: Stage) -> _Flow:
    """Pass each output to the next stage."""

    def run(text: str) -> str:
        for stage in stages:
            text = _invoke(stage, text)
        return text

    return _compose(run, *stages)


def parallel(*stages: Stage) -> _Flow:
    """Join concurrent outputs with newlines in declaration order."""

    def run(goal: str) -> str:
        with ThreadPoolExecutor(max_workers=len(stages)) as pool:
            futures = [
                pool.submit(copy_context().run, _invoke, stage, goal)
                for stage in stages
            ]
            return "\n".join(future.result() for future in futures)

    return _compose(run, *stages, workers=len(stages))


def conditional(
    predicate: Callable[[str], bool],
    yes: Stage,
    no: Stage,
) -> _Flow:
    """Run exactly one branch on the original input."""

    def run(goal: str) -> str:
        choice = predicate(goal)
        if not isinstance(choice, bool):
            raise ValueError("predicate must return a boolean")
        return _invoke(yes if choice else no, goal)

    return _compose(run, predicate, yes, no)


def supervisor(route: Stage, workers: Mapping[str, Stage]) -> _Flow:
    """Delegate the original goal to one registered worker."""
    if not isinstance(workers, Mapping) or not 1 <= len(workers) < _MAX_CALLS:
        raise ValueError("expected a nonempty bounded worker mapping")
    registry = dict(workers)
    if not all(_text(name).strip() for name in registry):
        raise ValueError("worker names must be nonblank")

    def run(goal: str) -> str:
        key = _invoke(route, goal)
        if key not in registry:
            raise ValueError("unknown worker")
        return _invoke(registry[key], goal)

    return _compose(run, route, *registry.values())


def researcher(search: Stage, synthesize: Stage) -> _Flow:
    """Synthesize evidence returned by the search stage."""
    return serial(search, synthesize)


def planner(plan: Stage, execute: Stage) -> _Flow:
    """Hand the generated plan to a trusted executor once."""
    return serial(plan, execute)


def critic(draft: Stage, review: Stage, revise: Stage) -> _Flow:
    """Revise once using the draft and its review, separated by a newline."""

    def run(goal: str) -> str:
        original = _invoke(draft, goal)
        notes = _invoke(review, original)
        return _invoke(revise, _text(original + "\n" + notes))

    return _compose(run, draft, review, revise)


def swarm(*workers: Stage, decide: Stage) -> _Flow:
    """Give the decision stage the ordered proposals from all peers."""
    return serial(parallel(*workers), decide)
