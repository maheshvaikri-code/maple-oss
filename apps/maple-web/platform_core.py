"""Fixed Core jobs for the authenticated gateway. Identity comes from the DB login."""

from typing import Any

import delegation

from maple.durable import Database, DurableClient, DurableError, DurableWorker
from maple.durable.client import definition

_VERSION = "1"
_LIMIT = 1_000_000
_COUNT = 256
_SUMMARY = "web.summary"
Plan = list[list[dict[str, Any]]]


def _spec(kind: object) -> tuple[str, Plan]:
    if kind == "compare":
        return delegation.WORKFLOW, delegation.plan()
    if kind == "summary":
        return _SUMMARY, [
            [{"name": "sum", "policy": "pure"}, {"name": "range", "policy": "pure"}],
            [{"name": "summary", "policy": "pure"}],
        ]
    raise ValueError("Unknown job kind")


def _values(payload: dict[str, Any]) -> list[int]:
    delegation._fields(payload, "values")
    values = payload["values"]
    if (
        type(values) is not list
        or not 1 <= len(values) <= _COUNT
        or any(type(n) is not int or not -_LIMIT <= n <= _LIMIT for n in values)
    ):
        raise ValueError("Invalid summary values")
    return values


def submit(client: DurableClient, body: dict[str, Any]) -> dict[str, str]:
    """Use one idempotency namespace across both kinds within each principal."""
    delegation._fields(body, "id", "kind", "input")
    workflow, plan = _spec(body["kind"])
    if workflow == delegation.WORKFLOW:
        return delegation.submit(client, {"id": body["id"], "request": body["input"]})
    key = delegation._id(body["id"])
    _values(body["input"])
    try:
        accepted = client.submit(key, workflow, _VERSION, body["input"], plan)
    except DurableError as exc:
        if exc.code == "IDEMPOTENCY_CONFLICT":
            raise ValueError("Job ID already used") from exc
        raise
    return {"receipt": delegation._id(accepted["run_id"])}


def _checked_summary(value: Any) -> dict[str, int]:
    if (
        type(value) is not dict
        or value.keys() != {"min", "max", "sum"}
        or any(type(n) is not int for n in value.values())
        or not (
            -_LIMIT <= value["min"] <= value["max"] <= _LIMIT
            and abs(value["sum"]) <= _LIMIT * _COUNT
        )
    ):
        raise DurableError("INVALID_SUMMARY_RESULT")
    return value


def _result(workflow: str, output: Any) -> dict[str, int | None]:
    name = "summary" if workflow == _SUMMARY else "compare"
    if type(output) is not dict or output.keys() != {name}:
        raise DurableError("INVALID_JOB_RESULT")
    if name == "summary":
        return {**_checked_summary(output[name])}
    winner = output[name]
    if winner is not None and (
        type(winner) is not int or not 0 <= winner < delegation._MAX_OFFERS
    ):
        raise DurableError("INVALID_COMPARISON_RESULT")
    return {"winner": winner}


def status(client: DurableClient, body: dict[str, Any]) -> dict[str, Any]:
    """Expose only the login's own receipt, even with broader Core grants."""
    delegation._fields(body, "kind", "receipt")
    workflow, plan = _spec(body["kind"])
    receipt = delegation._id(body["receipt"])
    try:
        run = client.status(receipt)
    except DurableError as exc:
        if exc.code == "FORBIDDEN":
            raise ValueError("Invalid receipt") from exc
        raise
    if (run["workspace"], run["principal"], run["workflow"], run["version"]) != (
        client.workspace,
        client.db.user,
        workflow,
        _VERSION,
    ):
        raise ValueError("Invalid receipt")
    state, stage = run["state"], run["stage"]
    if state not in ("queued", "running", "succeeded", "failed", "cancelled"):
        raise DurableError("INVALID_JOB_STATE")
    # Core returns only the active group. Submit and worker verify the full definition.
    if (
        not 0 <= stage < len(plan)
        or (state == "succeeded" and stage != len(plan) - 1)
        or sorted((t["name"], t["policy"]) for t in run["tasks"])
        != sorted((s["name"], s["policy"]) for s in plan[stage])
    ):
        raise DurableError("PLAN_MISMATCH")
    result = _result(workflow, client.result(receipt)) if state == "succeeded" else None
    return {"state": state, "result": result}


def install(db: Database, workspace: str, submitter: str, processor: str) -> None:
    """Owner bootstrap after Core installation and creation of dedicated logins."""
    for kind in ("summary", "compare"):
        workflow, plan = _spec(kind)
        db.define(workspace, workflow, _VERSION, plan)
        db.grant(processor, workspace, "worker", f"{workflow}@{_VERSION}")
    db.grant(submitter, workspace, "submitter")


def _total(payload: dict[str, Any], prior: dict[str, Any], key: str) -> int:
    return sum(_values(payload))


def _extrema(
    payload: dict[str, Any], prior: dict[str, Any], key: str
) -> dict[str, int]:
    values = _values(payload)
    return {"min": min(values), "max": max(values)}


def _combine(
    payload: dict[str, Any], prior: dict[str, Any], key: str
) -> dict[str, int]:
    return _checked_summary({"sum": prior["sum"], **prior["range"]})


def process(db: Database, workspace: str, agent_id: str, kind: str) -> bool:
    """Attempt one plan's worth of claims or stop at idle. Core schedules each claim."""
    workflow, plan = _spec(kind)
    if workflow == delegation.WORKFLOW:
        with delegation.worker(db, workspace, agent_id) as worker:
            return worker.run_once()
    spec = definition(workflow, _VERSION, plan)
    if not db.call("matches_definition", workspace, workflow, _VERSION, spec):
        raise DurableError("PLAN_MISMATCH")
    handlers = {"sum": _total, "range": _extrema, "summary": _combine}
    with DurableWorker(db, workspace, agent_id, workflow, _VERSION, handlers) as worker:
        for attempt in range(sum(map(len, plan))):
            if not worker.run_once():
                return attempt > 0
    return True
