# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""In-memory Observe analytics for two tenant-scoped journal records."""

from __future__ import annotations

from typing import Any

from maple.observe import Event, RateCard, summarize, usage

from ._scenario import STAGES, validate

_RATES = RateCard(
    "synthetic-v1", input_rate=1000, output_rate=2000, cached_rate=0, reasoning_rate=0
)


def _metrics(tenant: str, run: dict[str, Any], *, new: bool) -> dict[str, Any]:
    state = run["frames"][-1]["state"]
    selected = state["selected"] or {}
    event = Event(
        tenant,
        "time-travel",
        "draft",
        run["id"],
        0,
        "model",
        "ok",
        state["agent"],
        model=state["model"],
        score_bp=10000 if selected else 0,
    )
    metrics = summarize(
        [usage(event, state["promptTokens"], state["completionTokens"], rates=_RATES)]
    )
    tokens = metrics["prompt_tokens"] + metrics["completion_tokens"]
    cost = metrics["cost_nusd"]
    return {
        "supplier": selected.get("supplier"),
        "price": selected.get("price"),
        "days": selected.get("days"),
        "eligible": metrics["quality_bp"] == 10000,
        "tokens": tokens,
        "costNusd": cost,
        "newTokens": tokens if new else 0,
        "newCostNusd": cost if new else 0,
    }


def compare(tenant: str, left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Compare verified journal records for a replay or direct branch."""
    if type(tenant) is not str or tenant not in ("red", "blue"):
        raise ValueError("invalid fixture tenant")
    for run in (left, right):
        if type(run) is not dict or type(run.get("id")) is not str:
            raise ValueError("invalid fixture record")
        validate(run.get("frames", []), run.get("settings", {}))
    same = left["id"] == right["id"]
    if same:
        if left != right:
            raise ValueError("inconsistent replay")
        reused = len(STAGES)
    else:
        index = right.get("fork")
        if (
            right.get("parent") != left["id"]
            or type(index) is not int
            or not 0 <= index < len(STAGES) - 1
        ):
            raise ValueError("expected direct branch")
        reused = index + 1
        if left["frames"][:reused] != right["frames"][:reused]:
            raise ValueError("inconsistent branch prefix")
    # Draft is the only metered stage and always falls after a legal fork.
    baseline = _metrics(tenant, left, new=False)
    candidate = _metrics(tenant, right, new=not same)
    delta = {
        key: (
            candidate[key] - baseline[key]
            if candidate[key] is not None and baseline[key] is not None
            else None
        )
        for key in ("price", "days", "tokens", "costNusd")
    }
    return {
        "baseline": baseline,
        "candidate": candidate,
        "delta": delta,
        "reusedStages": reused,
    }
