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
"""Local harness policy, dispatch and evaluation contracts."""

import json
from typing import Any, Dict, List

import pytest

from maple.autonomy.tools import Tool
from maple.core.result import Result
from maple.harness.runner import HarnessCall, run_harness


@pytest.fixture
def dispatched() -> List[str]:
    return []


@pytest.fixture
def policy(dispatched: List[str]) -> Dict[str, Any]:
    def write(ticket: str) -> Result[str, Dict[str, Any]]:
        dispatched.append(ticket)
        return Result.ok("private-result")

    return dict(
        tools=[Tool("write", "", {"type": "object"}, write, requires_approval=True)],
        allowlist={"write"},
        costs={"write": 2},
        max_calls=2,
        max_cost=4,
        timeout_seconds=1,
        expected_output="private-result",
        expected_tools=["write"],
        approve=lambda call: True,
    )


CALL = HarnessCall("write", {"ticket": "private-ticket"})


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"allowlist": set()}, "tool_denied"),
        ({"max_cost": 0}, "cost_limit"),
        ({"approve": None}, "approval_denied"),
        ({"approve": lambda call: False}, "approval_denied"),
        ({"approve": lambda call: "yes"}, "approval_denied"),
    ],
)
def test_denial_has_no_effects(
    policy: Dict[str, Any], dispatched: List[str], change: Dict[str, Any], reason: str
) -> None:
    report = run_harness([CALL], **{**policy, **change})
    assert not report.passed and report.reason == reason
    assert not report.attempted_tools and report.spent == 0
    assert not dispatched


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"max_calls": 1}, "call_limit"),
        ({"max_cost": 3}, "cost_limit"),
        (
            {"approve": lambda call: call.arguments["ticket"] == "private-ticket"},
            "approval_denied",
        ),
    ],
)
def test_enforces_policy_each_time(
    policy: Dict[str, Any], dispatched: List[str], change: Dict[str, Any], reason: str
) -> None:
    report = run_harness(
        [CALL, HarnessCall("write", {"ticket": "other"})], **{**policy, **change}
    )
    assert not report.passed and report.reason == reason
    assert report.attempted_tools == ("write",) and report.spent == 2
    assert dispatched == ["private-ticket"]


@pytest.mark.parametrize(
    "change",
    [
        {"costs": {}},
        {"costs": {"write": -1}},
        {"costs": {"write": True}},
        {"costs": {"write": 1.2}},
        {"max_calls": True},
        {"max_calls": 257},
        {"max_cost": -1},
        {"max_cost": False},
        {"timeout_seconds": float("nan")},
        {"timeout_seconds": float("inf")},
        {"timeout_seconds": 0},
        {"allowlist": "write"},
        {"expected_tools": "write"},
    ],
)
def test_bad_policy_rejected_before_dispatch(
    policy: Dict[str, Any], dispatched: List[str], change: Dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        run_harness([CALL], **{**policy, **change})
    assert not dispatched


def test_duplicate_names_rejected(policy: Dict[str, Any]) -> None:
    policy["tools"] *= 2
    with pytest.raises(ValueError):
        run_harness([CALL], **policy)


@pytest.mark.parametrize(
    "calls,reason",
    [
        ([], "invalid_call"),
        ([HarnessCall("private-name")], "tool_denied"),
        ([HarnessCall("write", {"cancellation": None})], "invalid_call"),
        ([HarnessCall("write", {"ticket": "x" * 65537})], "invalid_call"),
    ],
)
def test_invalid_calls_not_reported(
    policy: Dict[str, Any], dispatched: List[str], calls: List[HarnessCall], reason: str
) -> None:
    report = run_harness(calls, **policy)
    assert report.reason == reason and not dispatched
    assert "private" not in repr(report)


def test_approval_cannot_change_arguments(
    policy: Dict[str, Any], dispatched: List[str]
) -> None:
    data = {"ticket": "original"}

    def approve(call: HarnessCall) -> bool:
        assert call.arguments == data
        data["ticket"] = "replaced"
        return True

    policy["approve"] = approve
    report = run_harness([HarnessCall("write", data)], **policy)
    assert dispatched == ["original"]
    assert json.loads(json.dumps(report.to_dict())) == {
        "passed": True,
        "reason": "passed",
        "attempted_tools": ["write"],
        "spent": 2,
        "outcome_passed": True,
        "trajectory_passed": True,
    }
    assert "private" not in repr(report)


@pytest.mark.parametrize("stage", ["approve", "handler"])
def test_exception_stops_run_and_hides_details(
    policy: Dict[str, Any], stage: str
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("private-error")

    if stage == "approve":
        policy["approve"] = fail
    else:
        policy["tools"][0].handler = fail
    report = run_harness([CALL, CALL], **policy)
    assert report.reason == ("approval_error" if stage == "approve" else "tool_error")
    assert report.spent == (0 if stage == "approve" else 2)
    assert report.trajectory_passed == (stage == "handler")
    assert not report.outcome_passed and not report.passed
    assert "private" not in json.dumps(report.to_dict())


@pytest.mark.parametrize("stage", ["approve", "handler"])
def test_expiry_rechecked_around_dispatch(
    policy: Dict[str, Any],
    stage: str,
    monkeypatch: pytest.MonkeyPatch,
    dispatched: List[str],
) -> None:
    now = [0.0]
    monkeypatch.setattr("maple.harness.runner.monotonic", lambda: now[0])

    def expire(*args: object, **kwargs: object) -> Any:
        now[0] = 1.0
        return True if stage == "approve" else Result.ok("private-result")

    if stage == "approve":
        policy["approve"] = expire
    else:
        policy["tools"][0].handler = expire
    report = run_harness([CALL], **policy)
    assert not report.passed and report.reason == "deadline"
    assert report.spent == (0 if stage == "approve" else 2)
    assert not dispatched


@pytest.mark.parametrize(
    "order,output,trajectory,outcome",
    [
        (["write", "read"], "private-result", True, True),
        (["read", "write"], "private-result", False, True),
        ([], "private-result", False, True),
        (["write", "read"], "wrong", True, False),
    ],
)
def test_evaluates_only_last_output_and_exact_order(
    policy: Dict[str, Any],
    order: List[str],
    output: str,
    trajectory: bool,
    outcome: bool,
) -> None:
    policy["tools"][0].handler = lambda **kwargs: Result.ok("first")
    policy["tools"].append(Tool("read", "", {}, lambda: Result.ok("private-result")))
    policy["allowlist"].add("read")
    policy["costs"]["read"] = 0
    policy.update(expected_tools=order, expected_output=output, max_cost=2)
    report = run_harness([CALL, HarnessCall("read")], **policy)
    assert report.outcome_passed == outcome and report.trajectory_passed == trajectory
    assert report.passed == (trajectory and outcome)
    assert report.reason == ("passed" if report.passed else "evaluation_failed")


def test_zero_cost_at_max_calls(policy: Dict[str, Any], dispatched: List[str]) -> None:
    policy.update(
        max_cost=0, costs={"write": 0}, max_calls=256, expected_tools=["write"] * 256
    )
    report = run_harness([CALL] * 256, **policy)
    assert report.passed and report.spent == 0
    assert len(dispatched) == len(report.attempted_tools) == 256


def test_tool_schema_checked_before_handler(
    policy: Dict[str, Any], dispatched: List[str]
) -> None:
    policy["tools"][0].parameters = {
        "type": "object",
        "properties": {"ticket": {"type": "integer"}},
    }
    report = run_harness([CALL, CALL], **policy)
    assert not dispatched
    assert report.reason == "tool_error"
    assert report.attempted_tools == ("write",) and report.spent == 2


def test_nested_argument_snapshot_is_detached(
    policy: Dict[str, Any],
) -> None:
    data = {"ticket": ["original"]}

    def approve(call: HarnessCall) -> bool:
        call.arguments["ticket"].append("callback-edit")
        data["ticket"].append("host-edit")
        return True

    policy["tools"][0].handler = lambda ticket: Result.ok(ticket)
    policy.update(approve=approve, expected_output=["original"])
    assert run_harness([HarnessCall("write", data)], **policy).passed


def test_handler_cannot_rewrite_expectation(policy: Dict[str, Any]) -> None:
    expected: List[str] = []

    def change(ticket: str) -> Result[List[str], Dict[str, Any]]:
        expected.append(ticket)
        return Result.ok(expected)

    policy.update(expected_output=expected)
    policy["tools"][0].handler = change
    report = run_harness([CALL], **policy)
    assert report.reason == "evaluation_failed"
    assert not report.outcome_passed and report.trajectory_passed


@pytest.mark.parametrize("setting", ["costs", "max_cost"])
def test_oversized_budget_fails_before_dispatch(
    setting: str, policy: Dict[str, Any], dispatched: List[str]
) -> None:
    policy[setting] = {"write": 2**53} if setting == "costs" else 2**53
    with pytest.raises(ValueError):
        run_harness([CALL], **policy)
    assert not dispatched
