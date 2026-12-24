# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Read-only summaries of authorized durable checkpoints."""

from __future__ import annotations

import re
from typing import Any

from maple.durable import DurableClient, DurableError

__all__ = ["inspect_run"]

_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_NEXT_ACTION = {
    "queued": "Check the scheduled start and compatible worker availability.",
    "running": "Monitor the lease and wait for completion or recovery.",
    "awaiting_approval": "Request independent review of this revision.",
    "needs_reconciliation": (
        "Check provider records against task_id. Resolve only verified success. "
        "Do not retry."
    ),
    "succeeded": "Read the recorded result with the durable client.",
    "cancelled": "Inspect the durable history for prior effects.",
    "failed": "Inspect the durable history for exhausted attempts and prior effects.",
}
_TASK_STATES = ("ready", "leased", "completed", "uncertain", "failed", "cancelled")


def _is_id(value: Any) -> bool:
    return isinstance(value, str) and _UUID.fullmatch(value) is not None


def _task_summary(task: Any) -> dict[str, Any]:
    if (
        not isinstance(task, dict)
        or not _is_id(task.get("task_id"))
        or task.get("state") not in _TASK_STATES
        or task.get("policy") not in ("pure", "keyed", "opaque")
        or type(task.get("generation")) is not int
        or not 0 <= task["generation"] <= 3
    ):
        raise DurableError("INVALID_STATUS")
    return {key: task[key] for key in ("task_id", "state", "policy", "generation")}


def inspect_run(client: DurableClient, run_id: str) -> dict[str, Any]:
    """Read one checkpoint by canonical UUID under the client's workspace grants.

    Return the current stage, tasks, revision and guidance without fetching
    results or changing the run. Raises DurableError for invalid identifiers,
    malformed status, missing access or database failures.
    """
    if not _is_id(run_id):
        raise DurableError("INVALID_RUN_ID")
    if not isinstance(client.workspace, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,100}", client.workspace
    ):
        raise DurableError("INVALID_WORKSPACE")

    status = client.status(run_id)
    # Project only bounded v1 fields, even if later authorities add more.
    if (
        not isinstance(status, dict)
        or status.get("run_id") != run_id
        or status.get("workspace") != client.workspace
        or not isinstance(status.get("state"), str)
        or status["state"] not in _NEXT_ACTION
        or type(status.get("revision")) is not int
        or not 0 <= status["revision"] < 2**63
        or type(status.get("stage")) is not int
        or not 0 <= status["stage"] < 64
        or not isinstance(status.get("tasks"), list)
        or not 1 <= len(status["tasks"]) <= 16
    ):
        raise DurableError("INVALID_STATUS")
    tasks = [_task_summary(task) for task in status["tasks"]]
    uncertain = any(task["state"] == "uncertain" for task in tasks)
    if uncertain != (status["state"] == "needs_reconciliation"):
        raise DurableError("INVALID_STATUS")
    return {
        "run_id": run_id,
        "workspace": client.workspace,
        "state": status["state"],
        "revision": status["revision"],
        "stage": status["stage"],
        "tasks": tasks,
        "next_action": _NEXT_ACTION[status["state"]],
    }
