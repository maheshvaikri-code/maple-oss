# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Enterprise RunServer POST envelopes. Values belong to the route handlers."""

from __future__ import annotations

from typing import Any

_AGENT_OPTIONS = ("context", "session_id", "run_id", "idempotency_key")
_ASSIGNED = (("assigned_agent",), ())

# Each entry lists required and optional keys after the host binds reviewer IDs.
# In four- and six-segment paths, None stands for a host-authorized identifier.
_FIELDS = {
    ("workflows", None, "runs"): (("state",), ("run_id",)),
    ("workflows", None, "runs", None, "resume"): ((), ("value",)),
    ("agents", None, "runs"): (("task",), _AGENT_OPTIONS),
    ("agent-routes", "runs"): (("capability", "task"), _AGENT_OPTIONS),
    ("agents", None, "runs", None, "restore"): (("checkpoint",), ("expected_version",)),
    ("agents", None, "runs", None, "resume"): ((), ()),
    ("agents", None, "runs", None, "cancel"): ((), ()),
    ("events",): (("event_type", "payload"), ("run_id",)),
    ("events", "batch"): (("events",), ("source_id",)),
    ("tasks",): (
        ("task_type",),
        (
            "payload",
            "priority",
            "requirements",
            "timeout_seconds",
            "max_retries",
            "metadata",
        ),
    ),
    ("tasks", "claim-next"): (("assigned_agent",), ("capabilities",)),
    ("tasks", None, "claim"): _ASSIGNED,
    ("tasks", None, "start"): _ASSIGNED,
    ("tasks", None, "heartbeat"): _ASSIGNED,
    ("tasks", None, "retry"): _ASSIGNED,
    ("tasks", None, "cancel"): _ASSIGNED,
    ("tasks", None, "complete"): (("assigned_agent",), ("result",)),
    ("tasks", None, "fail"): (("assigned_agent", "error"), ()),
    ("approvals", "notifications"): (("notification",), ()),
    ("approvals", None, "decide"): (("approved",), ()),
    ("interactions", "notifications"): (("notification",), ()),
    ("interactions", None, "respond"): (("actor_id", "response"), ()),
    ("interactions", None, "reject"): (("actor_id",), ("reason",)),
    ("interactions", None, "continue"): (("actor_id", "prompt", "input_schema"), ()),
    ("interactions", None, "consume"): ((), ()),
    ("handoffs",): (("record",), ()),
    ("handoffs", None, "accept"): (("target_agent_id",), ()),
    ("handoffs", None, "complete"): (
        ("target_agent_id", "target_goal_id"),
        ("result",),
    ),
    ("handoffs", None, "fail"): (("target_agent_id", "error_type"), ()),
}


def validate_fields(path: tuple[str, ...], body: dict[str, Any]) -> None:
    """Reject unknown enterprise POST routes and missing or extra envelope fields."""
    if not path or path[0] != "v1" or not all(path):
        raise ValueError("Invalid request path")
    route: tuple[str | None, ...] = path[1:]
    if len(path) == 4:
        route = (path[1], None, path[3])
    elif len(path) == 6:
        route = (path[1], None, path[3], None, path[5])
    fields = _FIELDS.get(route)
    if fields is None:
        raise ValueError("Unknown POST route")
    required, optional = fields
    if not set(required) <= body.keys() <= set(required + optional):
        raise ValueError("Invalid request fields")


def validate_envelope(path: tuple[str, ...], body: dict[str, Any]) -> None:
    """Check wire types before admission. Route handlers enforce domain constraints."""
    validate_fields(path, body)
    for name, value in body.items():
        # The application or the supplied interaction schema owns these values.
        if (
            name in {"value", "response"}
            or (name == "result" and path[1] == "tasks")
            or (name == "payload" and path[1] == "events")
        ):
            continue
        if value is None and name in {
            "run_id",
            "session_id",
            "context",
            "idempotency_key",
            "expected_version",
            "result",
            "capabilities",
            "source_id",
        }:
            continue
        if name in {
            "state",
            "checkpoint",
            "notification",
            "context",
            "input_schema",
            "record",
            "payload",
            "metadata",
            "result",
        }:
            valid = isinstance(value, dict)
        elif name in {"timeout_seconds", "priority", "max_retries", "expected_version"}:
            valid = type(value) is int
        elif name == "approved":
            valid = type(value) is bool
        elif name in {"capabilities", "requirements"}:
            valid = isinstance(value, list) and all(
                isinstance(item, str) for item in value
            )
        elif name == "events":
            # Per-item errors belong to the existing batch result contract.
            valid = isinstance(value, list)
        else:
            valid = isinstance(value, str)
        if not valid:
            raise ValueError("Invalid request field type")
