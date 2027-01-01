"""Reviewed offline Fleet skills and content-free Observe projections.

Only the trusted host constructs these registrations. Use the worker's
tenant and pseudonymous service actor for the static Connect grant.
"""

from __future__ import annotations

from functools import partial
from typing import Any

from maple.autonomy.evaluation import EvalResult
from maple.autonomy.workflow import Workflow, WorkflowContext, WorkflowPause
from maple.connect import Gateway, Operation
from maple.observe import Event, eval_event, summarize
from maple.timetravel._store import _uuid

__all__ = ["registry", "observe", "events"]
_Record = dict[str, Any]
_HANDBOOK = {
    "billing": ("B-101", "Compare the invoice with the order summary.", "accounts"),
    "access": ("A-203", "Check the assigned workspace role.", "identity"),
    "delivery": (
        "D-304",
        "Check the tracking reference against the dispatch log.",
        "shipping",
    ),
}
_SKILLS = ("support", "escalation")
_READ = "handbook.read"


def _validate(data: _Record) -> None:
    if (
        type(data) is not dict
        or data.keys() != {"topic", "units"}
        or type(data["topic"]) is not str
        or data["topic"] not in _HANDBOOK
        or type(data["units"]) is not int
        or not 1 <= data["units"] <= 20
    ):
        raise ValueError("invalid synthetic ticket")


def _article(args: dict[str, str], secret: str | None) -> _Record:
    code, guide, team = _HANDBOOK[args["topic"]]
    return dict(article=code, guide=guide, team=team)


def _read(tenant: str, actor: str, ctx: WorkflowContext) -> _Record:
    # Persist both audit callbacks with the native step, never the arguments.
    audit: list[_Record] = []

    def record(
        org: str, principal: str, operation: str, event: str, request: str
    ) -> None:
        audit.append(
            dict(
                tenant=org,
                actor=principal,
                operation=operation,
                event=event,
                request=request,
            )
        )

    gateway = Gateway(
        [
            Operation(
                _READ,
                "Read a synthetic handbook entry",
                ("topic",),
                _article,
                approval=False,
            )
        ],
        [(tenant, actor, _READ)],
        audit=record,
    )
    result = gateway.call(tenant, actor, _READ, {"topic": ctx.state["topic"]})
    return dict(result, connect=audit)


def _review(ctx: WorkflowContext) -> _Record:
    if ctx.resume_value is None:
        raise WorkflowPause({"question": "Approve this simulated action?"})
    if type(ctx.resume_value) is not bool:
        raise ValueError("expected a decision")
    return {"approved": ctx.resume_value}


def _finish(action: str, ctx: WorkflowContext) -> _Record:
    state = ctx.state
    article, guide, team = _HANDBOOK[state["topic"]]
    expected = "reply" if ctx.workflow_name == "support" else "escalate"
    if not state["approved"]:
        expected = "stopped"
    passed = (
        action == expected
        and (state["article"], state["guide"], state["team"]) == (article, guide, team)
        and [row["event"] for row in state["connect"]] == ["start", "success"]
    )
    return dict(outcome=action, score=10000 if passed else 0)


def _build(name: str, tenant: str, actor: str, model: str) -> Workflow:
    if model != "offline" or name not in _SKILLS:
        raise ValueError("unregistered skill or model")
    graph = Workflow(name)
    graph.add_node("lookup", partial(_read, tenant, actor)).unwrap()
    graph.set_entry_point("lookup").unwrap()
    if name == "escalation":
        action = "escalate"
        graph.add_node(
            "triage",
            lambda ctx: dict(
                queue=ctx.state["team"],
                priority="high" if ctx.state["units"] >= 10 else "normal",
            ),
        ).unwrap()
        graph.add_edge("lookup", "triage").unwrap()
        graph.add_edge("triage", "review").unwrap()
    else:
        action = "reply"
        graph.add_edge("lookup", "review").unwrap()
    graph.add_node("review", _review).unwrap()
    graph.add_conditional_edges(
        "review",
        lambda state: "yes" if state["approved"] else "no",
        {"yes": action, "no": "stopped"},
    ).unwrap()
    for outcome in (action, "stopped"):
        graph.add_node(outcome, partial(_finish, outcome)).unwrap()
        graph.add_edge(outcome).unwrap()
    return graph


def registry(tenant: str = "red", actor: str = "fleet-worker") -> dict[str, _Record]:
    """Return fresh descriptors. No user-selected imports, tools or models."""
    return {
        name: dict(
            tenant=tenant,
            revision="v1",
            factory=partial(_build, name, tenant, actor),
            editable=("topic", "units"),
            validate=_validate,
            cost=lambda data: 10 + data["units"] * 5,
            budget=100,
        )
        for name in _SKILLS
    }


def _records(tenant: str, summaries: list[_Record]) -> list[Event]:
    output: list[Event] = []
    for job in summaries:
        if job["status"] not in ("completed", "failed"):
            continue
        uid = _uuid(job["id"])
        name = job["workflow"]
        if name not in _SKILLS:
            raise ValueError("unexpected skill")
        metadata = dict(
            tenant=tenant,
            producer="fleet",
            trace_id=uid,
            timestamp_ms=job["timestamp_ms"],
            agent=name,
        )
        complete = job["status"] == "completed"
        output.append(
            Event(
                **metadata,
                event_id=f"{uid}.workflow",
                kind="workflow",
                workflow=name,
                status="ok" if complete else "error",
            )
        )
        if complete:
            score = job["score"]
            if type(score) is not int or score not in (0, 10000):
                raise ValueError("invalid functional score")
            output.append(
                eval_event(
                    EvalResult(name, score == 10000, score / 10000),
                    **metadata,
                    event_id=f"{uid}.eval",
                )
            )
    return output


def events(tenant: str, summaries: list[_Record]) -> list[_Record]:
    """Export terminal workflow and evaluation events from a tenant's history."""
    return [event.to_dict() for event in _records(tenant, summaries)]


def observe(tenant: str, summaries: list[_Record]) -> _Record:
    """Count terminal outcomes and passed checks. Tokens are reserved estimates."""
    groups = summarize(_records(tenant, summaries))["by_kind"]
    workflow = groups.get("workflow", {}).get("status_counts", {})
    evaluation = groups.get("eval", {}).get("status_counts", {})
    return dict(
        completed=workflow.get("ok", 0),
        failed=workflow.get("error", 0),
        passed=evaluation.get("ok", 0),
        tokens=sum(row["tokens"] for row in summaries),
    )
