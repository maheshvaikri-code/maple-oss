# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""A closed procurement fixture. Only the suffix of a branch runs a workflow."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict

from maple.autonomy import Workflow, WorkflowContext

State = Dict[str, Any]
DEFAULTS: State = {"budget": 1200, "days": 7, "agent": "value", "model": "brief"}
STAGES = ("request", "offers", "selection", "draft")
_OFFERS = [
    {"supplier": "Alder", "price": 900, "days": 6},
    {"supplier": "Birch", "price": 1100, "days": 3},
    {"supplier": "Cedar", "price": 1500, "days": 1},
]
_KEYS = (
    ("budget", "days"),
    ("offers",),
    ("agent", "selected"),
    ("model", "draft", "promptTokens", "completionTokens"),
)
# Finite output vocabulary for both the offline models and evidence checks.
_DRAFTS = {
    "brief": {
        None: "No eligible offer.",
        "Alder": "Consider Alder.",
        "Birch": "Consider Birch.",
        "Cedar": "Consider Cedar.",
    },
    "detailed": {
        None: "No offer meets both limits. Review the budget and delivery window.",
        "Alder": "Consider Alder at $900 with delivery in 6 days.",
        "Birch": "Consider Birch at $1100 with delivery in 3 days.",
        "Cedar": "Consider Cedar at $1500 with delivery in 1 day.",
    },
}
_PROMPT = 60
_COMPLETION = {"brief": 20, "detailed": 60}


def _keys(data: State, keys: tuple[str, ...]) -> None:
    if (
        type(data) is not dict
        or len(data) != len(keys)
        or any(type(k) is not str or k not in keys for k in data)
    ):
        raise ValueError("invalid fixture fields")


def _limits(state: State) -> None:
    for name, low, high in (("budget", 100, 10000), ("days", 1, 30)):
        value = state[name]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"invalid fixture {name}")


def _settings(settings: State) -> None:
    _keys(settings, tuple(DEFAULTS))
    _limits(settings)
    for name, options in (
        ("agent", ("value", "speed")),
        ("model", ("brief", "detailed")),
    ):
        if type(settings[name]) is not str or settings[name] not in options:
            raise ValueError(f"invalid fixture {name}")


def _offer(offer: State) -> None:
    _keys(offer, ("supplier", "price", "days"))
    if (
        type(offer["supplier"]) is not str
        or type(offer["price"]) is not int
        or type(offer["days"]) is not int
    ):
        raise ValueError("invalid offer")


def _eligible(offer: State, state: State) -> bool:
    return bool(offer["price"] <= state["budget"] and offer["days"] <= state["days"])


def _check_selection(state: State, settings: State) -> None:
    offers = state["offers"]
    for name in ("budget", "days", "agent"):
        if (
            type(state[name]) is not type(settings[name])
            or state[name] != settings[name]
        ):
            raise ValueError("inconsistent selection settings")
    selected = state["selected"]
    if selected is not None:
        _offer(selected)
        if selected not in offers or not _eligible(selected, state):
            raise ValueError("ineligible selection")
    rank = "price" if settings["agent"] == "value" else "days"
    for offer in offers:
        if _eligible(offer, state) and (
            selected is None or offer[rank] < selected[rank]
        ):
            raise ValueError("recorded selection contradicts agent strategy")


def _check_state(index: int, state: State, settings: State) -> None:
    _keys(state, sum(_KEYS[: index + 1], ()))
    if index < 0:
        return
    _limits(state)
    if index == 0:
        return
    offers = state["offers"]
    if type(offers) is not list or len(offers) != len(_OFFERS):
        raise ValueError("missing fixture offers")
    for offer in offers:
        _offer(offer)
    if offers != _OFFERS:
        raise ValueError("unexpected fixture offers")
    if index == 1:
        return
    _check_selection(state, settings)
    selected = state["selected"]
    if index == 2:
        return
    model = settings["model"]
    supplier = selected["supplier"] if selected else None
    if (
        type(state["model"]) is not str
        or state["model"] != model
        or type(state["draft"]) is not str
        or state["draft"] != _DRAFTS[model][supplier]
        or type(state["promptTokens"]) is not int
        or state["promptTokens"] != _PROMPT
        or type(state["completionTokens"]) is not int
        or state["completionTokens"] != _COMPLETION[model]
    ):
        raise ValueError("invalid fixture draft")


def validate(frames: list[State], settings: State) -> None:
    """Check recorded evidence without running stage handlers."""
    _settings(settings)
    if type(frames) is not list or len(frames) != len(STAGES):
        raise ValueError("incomplete fixture history")
    for index, frame in enumerate(frames):
        _keys(frame, ("stage", "state"))
        if type(frame["stage"]) is not str or frame["stage"] != STAGES[index]:
            raise ValueError("unexpected fixture stage")
        _check_state(index, frame["state"], settings)
    if frames[2]["state"]["selected"] != frames[3]["state"]["selected"]:
        raise ValueError("draft changed selection")


def step(stage: str, prior: State, settings: State) -> State:
    """Execute one fixed stage with a detached cumulative state."""
    _settings(settings)
    if type(stage) is not str or stage not in STAGES:
        raise ValueError("unknown fixture stage")
    _check_state(STAGES.index(stage) - 1, prior, settings)
    state = deepcopy(prior)
    state.update(budget=settings["budget"], days=settings["days"])
    if stage == "offers":
        state["offers"] = deepcopy(_OFFERS)
    elif stage == "selection":
        eligible = (o for o in state["offers"] if _eligible(o, state))
        rank = "price" if settings["agent"] == "value" else "days"
        state.update(
            agent=settings["agent"],
            selected=deepcopy(min(eligible, key=lambda o: o[rank], default=None)),
        )
    elif stage == "draft":
        model = settings["model"]
        supplier = state["selected"]["supplier"] if state["selected"] else None
        state.update(
            model=model,
            draft=_DRAFTS[model][supplier],
            promptTokens=_PROMPT,
            completionTokens=_COMPLETION[model],
        )
    return state


def fork(
    frames: list[State], settings: State, index: int, changes: State
) -> tuple[list[State], State]:
    """Preserve the checkpoint, then run only its successors offline."""
    validate(frames, settings)
    if type(index) is not int or not 0 <= index < len(STAGES) - 1:
        raise ValueError("invalid fork checkpoint")
    allowed = ("model",) if index == 2 else tuple(DEFAULTS)
    if (
        type(changes) is not dict
        or len(changes) > len(allowed)
        or any(type(k) is not str or k not in allowed for k in changes)
    ):
        raise ValueError("invalid fork fields")
    checkpoint = frames[index]["state"]
    inherited = {name: checkpoint.get(name, value) for name, value in settings.items()}
    effective = {**inherited, **changes}
    _settings(effective)
    if effective == inherited:
        raise ValueError("change at least one setting")

    def execute(ctx: WorkflowContext) -> State:
        history = ctx.state["frames"]
        state = step(ctx.node_name, history[-1]["state"], effective)
        return {"frames": [*history, {"stage": ctx.node_name, "state": state}]}

    suffix = STAGES[index + 1 :]
    workflow = Workflow("offline-branch")
    for stage in suffix:
        workflow.add_node(stage, execute).unwrap()
    workflow.set_entry_point(suffix[0]).unwrap()
    for source, target in zip(suffix, suffix[1:]):
        workflow.add_edge(source, target).unwrap()
    workflow.add_edge(suffix[-1]).unwrap()
    run = workflow.run({"frames": frames[: index + 1]}).unwrap()
    if run.status != "completed":
        raise RuntimeError("offline workflow failed")
    result = run.state["frames"]
    validate(result, effective)
    return result, effective
