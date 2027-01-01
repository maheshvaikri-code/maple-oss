"""Opt-in synthetic model substitution exercise with a disposable journal."""

from __future__ import annotations

import argparse
import json
from typing import Any

from maple.autonomy.workflow import Workflow, WorkflowContext
from maple.durable import Database
from maple.timetravel import WorkflowTimeline
from tests.time_travel_lab import cluster
from tools._workspace_answer import MODELS, respond


def trial(db: Database, selected: str) -> dict[str, Any]:
    calls: list[str] = []

    def build(model: str) -> Workflow:
        graph = Workflow("handbook")

        def prepare(ctx: WorkflowContext) -> dict[str, str]:
            calls.append("prepare")
            return {"topic": "returns"}

        def answer(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append(model)
            draft, source, usage = respond(
                "red",
                "alice",
                "Can I return my order?",
                [],
                model=None if model == "offline" else model,
            )
            return {"draft": draft, "source": source, "usage": usage}

        graph.add_node("prepare", prepare).unwrap()
        graph.add_node("answer", answer).unwrap()
        graph.set_entry_point("prepare").unwrap()
        graph.add_edge("prepare", "answer").unwrap()
        graph.add_edge("answer").unwrap()
        return graph

    client = WorkflowTimeline(db, "red", "analyst", role="runner")
    client.register("handbook", "v1", build, models=("offline", *MODELS))
    root = client.run("handbook", {}, key="offline")
    args = (root["id"], root["digest"], 1)
    child = client.rerun(*args, key="local", model=selected)
    frame = client.replay(child["id"], len(child["payload"]["frames"]) - 1)
    assert client.rerun(*args, key="local", model=selected) == child
    assert client.get(root["id"]) == root
    assert calls == ["prepare", "offline", selected]
    assert frame["status"] == "completed"
    state = frame["state"]
    assert state["draft"] and state["usage"]["model"] and selected in state["source"]
    return {"calls": calls, "usage": state["usage"], "identicalRetry": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=MODELS)
    args = parser.parse_args()
    with cluster() as owner:
        WorkflowTimeline(owner, "red", "ops", role="archivist").install()
        print(json.dumps(trial(owner, args.model)))
