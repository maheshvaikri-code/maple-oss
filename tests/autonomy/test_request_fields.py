# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Enterprise POST envelopes after reviewer identity binding."""

from __future__ import annotations

from copy import deepcopy

import pytest

from maple.autonomy._request_fields import validate_envelope, validate_fields


@pytest.mark.parametrize(
    "route,required,optional",
    [
        ("workflows/w/runs", "state", "run_id"),
        ("workflows/w/runs/r/resume", "", "value"),
        ("agents/a/runs", "task", "context session_id run_id idempotency_key"),
        (
            "agent-routes/runs",
            "task capability",
            "context session_id run_id idempotency_key",
        ),
        ("agents/a/runs/r/restore", "checkpoint", "expected_version"),
        ("agents/a/runs/r/resume", "", ""),
        ("agents/a/runs/r/cancel", "", ""),
        ("events", "event_type payload", "run_id"),
        ("events/batch", "events", "source_id"),
        (
            "tasks",
            "task_type",
            "payload metadata requirements priority timeout_seconds max_retries",
        ),
        ("tasks/claim-next", "assigned_agent", "capabilities"),
        ("tasks/t/claim", "assigned_agent", ""),
        ("tasks/t/start", "assigned_agent", ""),
        ("tasks/t/heartbeat", "assigned_agent", ""),
        ("tasks/t/cancel", "assigned_agent", ""),
        ("tasks/t/retry", "assigned_agent", ""),
        ("tasks/t/complete", "assigned_agent", "result"),
        ("tasks/t/fail", "assigned_agent error", ""),
        ("approvals/notifications", "notification", ""),
        ("approvals/a/decide", "approved", ""),
        ("interactions/notifications", "notification", ""),
        ("interactions/i/respond", "response actor_id", ""),
        ("interactions/i/reject", "actor_id", "reason"),
        ("interactions/i/continue", "actor_id prompt input_schema", ""),
        ("interactions/i/consume", "", ""),
        ("handoffs", "record", ""),
        ("handoffs/h/accept", "target_agent_id", ""),
        ("handoffs/h/complete", "target_agent_id target_goal_id", "result"),
        ("handoffs/h/fail", "target_agent_id error_type", ""),
    ],
)
def test_exact_envelope(route: str, required: str, optional: str) -> None:
    path = ("v1", *route.split("/"))
    body = dict.fromkeys(required.split())
    validate_fields(path, body)
    body.update(dict.fromkeys(optional.split()))
    validate_fields(path, body)
    for field in required.split():
        with pytest.raises(ValueError):
            validate_fields(path, {k: v for k, v in body.items() if k != field})
    with pytest.raises(ValueError) as error:
        validate_fields(path, dict(body, private_extension="private_value"))
    assert "private" not in str(error.value)


@pytest.mark.parametrize(
    "route",
    [
        "v2/events",
        "v1/events/search",
        "v1/workflows/w/run",
        "v1/agents/a/runs/r/history",
        "v1/agents/a/other/r/cancel",
        "v1/agents/a/runs/r/cancel/extra",
        "v1/tasks/t/unknown",
        "v1/interactions/i/decide",
    ],
)
def test_unknown_post_shape(route: str) -> None:
    with pytest.raises(ValueError):
        validate_fields(tuple(route.split("/")), {})


def test_enterprise_decision_cannot_edit_arguments() -> None:
    with pytest.raises(ValueError):
        validate_fields(
            ("v1", "approvals", "a", "decide"),
            {"approved": True, "edited_arguments": {}},
        )


def test_opaque_payload_is_preserved() -> None:
    body = {
        "event_type": "sample",
        "payload": {"actor_id": "user", "custom": [{"extra": 1}]},
    }
    original = deepcopy(body)
    validate_fields(("v1", "events"), body)
    assert body == original


@pytest.mark.parametrize(
    "route,body",
    [
        ("workflows/w/runs", {"state": []}),
        ("approvals/a/decide", {"approved": 1}),
        ("tasks", {"task_type": "demo", "timeout_seconds": True}),
        ("tasks", {"task_type": "demo", "requirements": ["ok", 2]}),
        ("tasks", {"task_type": "demo", "payload": []}),
        ("agents/a/runs/r/restore", {"checkpoint": {}, "expected_version": False}),
        ("agents/a/runs", {"task": "hello", "context": 0}),
        (
            "interactions/i/continue",
            {"actor_id": "a", "prompt": [], "input_schema": {}},
        ),
        ("events/batch", {"events": {}}),
        (
            "handoffs/h/complete",
            {"target_agent_id": "a", "target_goal_id": "b", "result": []},
        ),
    ],
)
def test_envelope_types(route: str, body: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        validate_envelope(("v1", *route.split("/")), body)


@pytest.mark.parametrize(
    "route,body",
    [
        ("tasks/t/complete", {"assigned_agent": "demo", "result": [1]}),
        ("events", {"event_type": "demo", "payload": False, "run_id": None}),
        ("interactions/i/respond", {"actor_id": "demo", "response": 1}),
        ("workflows/w/runs/r/resume", {"value": [None, "ok"]}),
        ("agents/a/runs/r/restore", {"checkpoint": {}, "expected_version": None}),
    ],
)
def test_application_owned_values(route: str, body: dict[str, object]) -> None:
    validate_envelope(("v1", *route.split("/")), body)
