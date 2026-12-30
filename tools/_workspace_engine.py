"""Private Workspace lab bridge to the MAPLE durable authority."""

from __future__ import annotations

from math import isfinite
from time import monotonic, sleep
from typing import Any, Callable

from maple.durable import Database, DurableClient, DurableError, DurableWorker
from tools._workspace_answer import MODELS
from tools._workspace_state import Conflict

_WORKFLOW = "handbook"
_NODES = ("router", "researcher", "evaluator")
_TENANTS = ("red", "blue")
_KINDS = (
    "accepted",
    "queued",
    "claimed",
    "completed",
    "retry_scheduled",
    "recovery_stopped",
    "failed",
    "uncertain",
    "succeeded",
    "cancel",
    "cancelled",
    "resolve",
)


class Uncertain(Exception):
    """An opaque action needs reconciliation before further work."""


def _version(db: Database, model: str | None) -> str:
    # Database.connect enforces private directory permissions and socket type.
    if (
        not db.unix_sock
        or db.host is not None
        or db.database != "maple_workspace_runtime"
    ):
        raise DurableError("INVALID_DATABASE_CONFIG")
    if model is not None and model not in MODELS:
        raise DurableError("INVALID_MODEL")
    return f"v1-{model or 'pure'}"


def _plan(model: str | None) -> list[list[dict[str, Any]]]:
    return [
        [
            {
                "name": node,
                "policy": "opaque" if node == "evaluator" and model else "pure",
            }
        ]
        for node in _NODES
    ]


def install(db: Database, model: str | None) -> None:
    """Pin each tenant's workflow and grant local lab permissions."""
    version = _version(db, model)
    db.install()
    for tenant in _TENANTS:
        db.define(tenant, _WORKFLOW, version, _plan(model))
        db.grant(db.user, tenant, "submitter")
        db.grant(db.user, tenant, "worker", f"{_WORKFLOW}@{version}")


def worker(
    db: Database,
    tenant: str,
    model: str | None,
    node: str,
    agent_id: str,
    handler: Callable[[Any, dict[str, Any], str], object],
) -> DurableWorker:
    """Create a single-stage registration for one tenant and model."""
    version = _version(db, model)
    if tenant not in _TENANTS:
        raise DurableError("INVALID_TENANT")
    if node not in _NODES:
        raise DurableError("INVALID_NODE")
    return DurableWorker(
        db, tenant, agent_id, _WORKFLOW, version, {node: handler}, lease_seconds=3
    )


def _progress(event: dict[str, Any]) -> dict[str, Any]:
    kind = event["kind"]
    stage = event["stage"]
    return dict(
        revision=event["revision"],
        stage=(
            _NODES[stage]
            if kind != "succeeded" and 0 <= stage < len(_NODES)
            else "workflow"
        ),
        kind=kind if kind in _KINDS else "transition",
        attempt=event["generation"] or 0,
    )


def drive(
    db: Database,
    payload: dict[str, Any],
    notify: Callable[[dict[str, Any]], None],
    *,
    timeout: float = 35.0,
) -> dict[str, Any]:
    """Submit or resume a turn. A disconnected waiter leaves the run intact."""
    if not isfinite(timeout) or timeout <= 0:
        raise TimeoutError
    deadline = monotonic() + timeout
    model = payload["model"]
    version = _version(db, model)
    tenant = payload["tenant"]
    if tenant not in _TENANTS:
        raise DurableError("INVALID_TENANT")
    client = DurableClient(db, tenant)
    try:
        receipt = client.submit(
            payload["run"], _WORKFLOW, version, payload, _plan(model)
        )
    except DurableError as exc:
        if exc.code == "IDEMPOTENCY_CONFLICT":
            raise Conflict("run already submitted with different inputs") from exc
        raise

    run = receipt["run_id"]
    seen = 0

    def remaining() -> float:
        seconds = deadline - monotonic()
        if seconds <= 0:
            raise TimeoutError
        return seconds

    while True:
        remaining()
        # Read status first so a terminal observation always includes final history.
        state = client.status(run)["state"]
        remaining()
        for event in client.history(run)[seen:]:
            remaining()
            notify(_progress(event))
            seen += 1
        remaining()
        if state == "succeeded":
            result = client.result(run)["evaluator"]
            remaining()
            if not isinstance(result, dict):
                raise DurableError("INVALID_RESULT")
            return result
        if state == "needs_reconciliation":
            raise Uncertain
        if state not in ("queued", "running"):
            raise DurableError("WORKFLOW_FAILED")
        sleep(min(0.05, remaining()))
