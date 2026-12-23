# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy
# (Mahesh Vaikri)
#
# This file is part of MAPLE - Multi Agent Protocol Language Engine.
#
# MAPLE - Multi Agent Protocol Language Engine is free software: you can
# redistribute it and/or modify it under the terms of the GNU Affero General
# Public License as published by the Free Software Foundation, either version 3
# of the License, or (at your option) any later version.
# MAPLE - Multi Agent Protocol Language Engine is distributed in the hope that
# it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details. You should have received a copy of
# the GNU Affero General Public License along with MAPLE - Multi Agent Protocol
# Language Engine. If not, see <https://www.gnu.org/licenses/>.
"""Ephemeral, synchronous checks for trusted local MAPLE tools."""

from __future__ import annotations

import math
import re
from copy import deepcopy
from dataclasses import dataclass, field
from time import monotonic
from typing import (
    Any,
    Callable,
    Collection,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

from ..autonomy.evaluation import (
    EvalCase,
    EvalObservation,
    EvalTrajectoryStep,
    EvaluationHarness,
)
from ..autonomy.tools import Tool

__all__ = ["HarnessCall", "HarnessReport", "run_harness"]

_MAX_COST = 2**53 - 1  # Exact integer in common JSON consumers
_MAX_CALLS = 256  # MAPLE evaluation trajectory limit
_NAME = re.compile(r"[a-zA-Z0-9_.:-]{1,128}")


@dataclass(frozen=True)
class HarnessCall:
    """A registered tool name and bounded JSON keyword arguments."""

    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class HarnessReport:
    """Dispatch evidence containing only public tool identifiers and verdicts."""

    passed: bool
    reason: str
    attempted_tools: Tuple[str, ...]
    spent: int
    outcome_passed: bool
    trajectory_passed: bool

    def to_dict(self) -> Dict[str, object]:
        """Return a detached JSON-compatible summary."""
        return {
            "passed": self.passed,
            "reason": self.reason,
            "attempted_tools": list(self.attempted_tools),
            "spent": self.spent,
            "outcome_passed": self.outcome_passed,
            "trajectory_passed": self.trajectory_passed,
        }


def _registry(
    tools: Sequence[Tool], allowlist: Collection[str], costs: Mapping[str, int]
) -> Dict[str, Tuple[Tool, int, bool]]:
    if isinstance(allowlist, str) or not isinstance(allowlist, Collection):
        raise ValueError("allowlist must be a collection of registered tool names")
    if not isinstance(costs, Mapping) or not isinstance(tools, Sequence):
        raise ValueError("provide a sequence of tools and a mapping of costs")
    registry: Dict[str, Tuple[Tool, int, bool]] = {}
    for tool in tools:
        if (
            not isinstance(tool, Tool)
            or type(tool.name) is not str
            or not _NAME.fullmatch(tool.name)
            or tool.name in registry
            or type(tool.requires_approval) is not bool
        ):
            raise ValueError(
                "tools need unique public identifiers and boolean approval flags"
            )
        cost = costs.get(tool.name)
        if type(cost) is not int or not 0 <= cost <= _MAX_COST:
            raise ValueError("each tool requires an integer cost in 0..2**53-1")
        registry[tool.name] = (tool, cost, tool.requires_approval)
    if any(type(name) is not str or name not in registry for name in allowlist):
        raise ValueError("allowlist must contain only registered names")
    return {name: registry[name] for name in allowlist}


def _arguments(call: HarnessCall) -> Optional[Dict[str, Any]]:
    if not isinstance(call.arguments, Mapping):
        return None
    try:
        arguments = dict(call.arguments)
        if any(
            type(key) is not str or key in {"self", "cancellation"} for key in arguments
        ):
            return None
        if EvalTrajectoryStep(call.name, arguments).validate() is not None:
            return None
        return deepcopy(arguments)
    except Exception:
        # Caller-provided mappings and copy hooks can raise arbitrary exceptions.
        return None


def run_harness(
    calls: Sequence[HarnessCall],
    *,
    tools: Sequence[Tool],
    allowlist: Collection[str],
    costs: Mapping[str, int],
    max_calls: int,
    max_cost: int,
    timeout_seconds: float,
    expected_output: object,
    expected_tools: Sequence[str],
    approve: Optional[Callable[[HarnessCall], bool]] = None,
) -> HarnessReport:
    """Execute a nonempty plan once, stopping at the first failure.

    Use trusted, synchronous tools with public names. Invalid policy raises
    ValueError. Set max_calls to 1..256, costs and max_cost to integers
    in 0..2**53-1, and timeout_seconds to a positive finite duration. A protected
    call needs literal True from approve on a detached copy of the call.

    Charge every Tool.execute attempt, including validation and handler errors.
    Deadlines are cooperative and cannot undo effects. No retries or persistence.
    Compare the final successful output using MAPLE evaluation equality and
    check the exact dispatched names, including duplicates, even on failure.
    """
    if type(max_calls) is not int or not 1 <= max_calls <= _MAX_CALLS:
        raise ValueError("max_calls must be an integer between 1 and 256")
    if type(max_cost) is not int or not 0 <= max_cost <= _MAX_COST:
        raise ValueError("max_cost must be an integer in 0..2**53-1")
    if type(timeout_seconds) not in (int, float) or not 0 < timeout_seconds < math.inf:
        raise ValueError("timeout_seconds must be positive and finite")
    if (
        not isinstance(expected_tools, Sequence)
        or isinstance(expected_tools, str)
        or len(expected_tools) > _MAX_CALLS
    ):
        raise ValueError("expected_tools must be a bounded sequence of names")
    expected = tuple(expected_tools)
    # Handlers may share a reference to the expected value. Freeze its
    # initial contents before approval or tool code can change the verdict.
    try:
        baseline = deepcopy(expected_output)
    except Exception:
        raise ValueError("expected_output must support copying") from None
    case = EvalCase("harness", None, baseline, expected_tool_names=expected)
    if case.validate() is not None:
        raise ValueError("invalid harness expectations")
    registry = _registry(tools, allowlist, costs)
    started = monotonic()
    attempted: List[str] = []
    spent = 0

    def report(reason: str, outcome: bool = False) -> HarnessReport:
        names = tuple(attempted)
        return HarnessReport(
            reason == "passed", reason, names, spent, outcome, names == expected
        )

    for call in calls:
        if len(attempted) >= max_calls:
            return report("call_limit")
        if monotonic() - started >= timeout_seconds:
            return report("deadline")
        if not isinstance(call, HarnessCall) or type(call.name) is not str:
            return report("invalid_call")
        name = call.name
        entry = registry.get(name)
        if entry is None:
            return report("tool_denied")
        tool, cost, protected = entry
        if spent + cost > max_cost:
            return report("cost_limit")
        arguments = _arguments(call)
        if arguments is None:
            return report("invalid_call")
        if protected:
            try:
                if (
                    approve is None
                    or approve(HarnessCall(name, deepcopy(arguments))) is not True
                ):
                    return report("approval_denied")
            except Exception:
                return report("approval_error")
        if monotonic() - started >= timeout_seconds:
            return report("deadline")
        attempted.append(name)
        spent += cost
        try:
            result = tool.execute(**arguments)
            if result.is_err():
                return report("tool_error")
            output = result.unwrap()
        except Exception:
            return report("tool_error")
        if monotonic() - started >= timeout_seconds:
            return report("deadline")

    if not attempted:
        return report("invalid_call")
    names = tuple(attempted)
    try:
        evaluation = EvaluationHarness().run(
            [case], lambda _: EvalObservation(output, names)
        )
    except Exception:
        # Even redaction can fail on a malformed tool output.
        return report("evaluation_failed")
    if monotonic() - started >= timeout_seconds:
        return report("deadline")
    if evaluation.is_err():
        return report("evaluation_failed")
    verdict = evaluation.unwrap().results[0]
    outcome = all(
        error["errorType"] == "EVAL_TRAJECTORY_MISMATCH" for error in verdict.errors
    )
    passed = verdict.passed and names == expected
    return report("passed" if passed else "evaluation_failed", outcome)
