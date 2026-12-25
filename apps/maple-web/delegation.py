"""One anonymous advisory workflow in a dedicated Core workspace."""

from typing import Any
from uuid import UUID

from maple.durable import Database, DurableClient, DurableError, DurableWorker
from maple.durable.client import definition

WORKFLOW = "web.compare"
VERSION = "1"
_MAX_OFFERS = 32
_MAX_CENTS = 100_000_000
_MAX_DAYS = 365


def plan() -> list[list[dict[str, str]]]:
    """Immutable definition for the deployment owner to register."""
    return [[{"name": "compare", "policy": "pure"}]]


def _fields(value: Any, *keys: str) -> None:
    if type(value) is not dict or value.keys() != set(keys):
        raise ValueError("Invalid comparison fields")


def _id(value: Any) -> str:
    if not isinstance(value, str) or len(value) != 36:
        raise ValueError("Invalid identifier")
    parsed = UUID(value)
    if parsed.version != 4 or str(parsed) != value:
        raise ValueError("Expected canonical UUIDv4")
    return value


def _bounded(value: Any, limit: int) -> None:
    if type(value) is not int or not 1 <= value <= limit:
        raise ValueError("Invalid comparison quantity")


def _validate(request: Any) -> None:
    _fields(request, "budgetCents", "maxDays", "offers")
    _bounded(request["budgetCents"], _MAX_CENTS)
    _bounded(request["maxDays"], _MAX_DAYS)
    offers = request["offers"]
    if type(offers) is not list or not 1 <= len(offers) <= _MAX_OFFERS:
        raise ValueError("Invalid offer count")
    for offer in offers:
        _fields(offer, "cents", "days", "approved")
        _bounded(offer["cents"], _MAX_CENTS)
        _bounded(offer["days"], _MAX_DAYS)
        if type(offer["approved"]) is not bool:
            raise ValueError("Invalid approval flag")


def submit(client: DurableClient, body: dict[str, Any]) -> dict[str, str]:
    """Replay identical submissions under the same workspace and principal."""
    _fields(body, "id", "request")
    key = _id(body["id"])
    request = body["request"]
    _validate(request)
    try:
        receipt = client.submit(key, WORKFLOW, VERSION, request, plan())
    except DurableError as exc:
        if exc.code == "IDEMPOTENCY_CONFLICT":
            raise ValueError("Comparison ID already used") from exc
        raise
    return {"receipt": _id(receipt["run_id"])}


def status(client: DurableClient, body: dict[str, Any]) -> dict[str, Any]:
    """Project only comparison state and a zero-based winning index."""
    _fields(body, "receipt")
    receipt = _id(body["receipt"])
    try:
        run = client.status(receipt)
    except DurableError as exc:
        if exc.code == "FORBIDDEN":
            raise ValueError("Invalid receipt") from exc
        raise
    if run["workflow"] != WORKFLOW or run["version"] != VERSION:
        raise ValueError("Invalid receipt")
    state = run["state"]
    if state not in ("queued", "running", "succeeded", "failed", "cancelled"):
        raise DurableError("INVALID_COMPARISON_STATE")
    winner = None
    if state == "succeeded":
        winner = client.result(receipt)["compare"]
        if winner is not None and (
            type(winner) is not int or not 0 <= winner < _MAX_OFFERS
        ):
            raise DurableError("INVALID_COMPARISON_RESULT")
    return {"status": state, "winner": winner}


def _compare(
    request: dict[str, Any], prior: dict[str, Any], effect_key: str
) -> int | None:
    _validate(request)
    eligible = (
        (offer["cents"], offer["days"], index)
        for index, offer in enumerate(request["offers"])
        if offer["approved"]
        and offer["cents"] <= request["budgetCents"]
        and offer["days"] <= request["maxDays"]
    )
    best = min(eligible, default=None)
    return best[2] if best else None


def worker(db: Database, workspace: str, agent_id: str) -> DurableWorker:
    """Check the pinned plan before registering a separate comparison worker."""
    spec = definition(WORKFLOW, VERSION, plan())
    if not db.call("matches_definition", workspace, WORKFLOW, VERSION, spec):
        raise DurableError("PLAN_MISMATCH")
    return DurableWorker(
        db, workspace, agent_id, WORKFLOW, VERSION, {"compare": _compare}
    )
