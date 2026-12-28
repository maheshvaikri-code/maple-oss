"""Read-only triage for a single Studio workspace."""

from __future__ import annotations

import re
from typing import Any

from tools._studio_data import StudioData
from tools._studio_history import investigate

_LIMIT = 50
_TASKS = 100
_GUIDANCE = {
    "needs_reconciliation": "Do not retry. Match the provider receipt to the uncertain task and ask an authorized operator to reconcile the outcome.",
    "awaiting_approval": "Ask an independent approver to verify the workflow version and pending stage before authorizing it.",
    "failed": "Inspect the failed task and its last generation. Confirm any external effects with the operator before resubmitting.",
}


def incidents(source: StudioData, body: object) -> dict[str, Any] | None:
    if not isinstance(body, dict) or (body and set(body) != {"id"}):
        raise ValueError("Expected an empty request or a run identifier")
    if body:
        return _detail(source, body)

    source._changes().current()
    with source._runtime._transaction() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        # Reserve space for each queue even during a burst of failures.
        cur.execute(
            """
            SELECT r.run_id,r.workflow,r.version,r.state,r.created_at
              FROM (VALUES (1,'needs_reconciliation'),(2,'awaiting_approval'),
                           (3,'failed')) AS q(priority,state)
              CROSS JOIN LATERAL (
                SELECT run_id,workflow,version,state,created_at
                  FROM maple_v1.runs WHERE workspace=%s AND state=q.state
                 ORDER BY created_at DESC, run_id LIMIT %s
              ) r
             ORDER BY q.priority,r.created_at DESC,r.run_id
        """,
            (source._workspace, _LIMIT + 1),
        )
        rows = cur.fetchall()
    counts = dict.fromkeys(_GUIDANCE, 0)
    runs = []
    for key, workflow, version, state, created in rows:
        counts[state] += 1
        if counts[state] <= _LIMIT:
            runs.append(
                dict(
                    id=key,
                    workflow=workflow,
                    version=version,
                    state=state,
                    created=created.isoformat(),
                    guidance=_GUIDANCE[state],
                )
            )
    return dict(workspace=source._workspace, runs=runs, more=len(rows) > len(runs))


def _detail(source: StudioData, body: dict[str, Any]) -> dict[str, Any] | None:
    report = investigate(source, body)
    if report is None:
        return None
    with source._runtime._transaction() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        # A transition after investigate must not pair old evidence with new advice.
        cur.execute(
            """
            SELECT r.version,r.state,t.name,t.stage,t.state,t.agent_id,t.generation,
                   (SELECT max(revision) FROM maple_v1.events WHERE run_id=r.run_id)
              FROM maple_v1.runs r LEFT JOIN maple_v1.tasks t USING(run_id)
             WHERE r.workspace=%s AND r.run_id=%s AND r.workflow=%s
             ORDER BY t.stage DESC,t.name LIMIT %s
        """,
            (source._workspace, report["id"], report["workflow"], _TASKS + 1),
        )
        rows = cur.fetchall()
    if not rows:
        return None
    version, state = rows[0][:2]
    if str(rows[0][-1]) != report["events"][-1]["revision"]:
        raise ValueError("Run changed during inspection")
    pins = vars(source).get("lab_nodes", {})
    tasks = []
    for _, _, name, stage, status, agent, generation, _ in rows[:_TASKS]:
        if name is None:
            continue
        node = pins.get((source._workspace, report["workflow"], version, name))
        if node is not None and (
            not isinstance(node, str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", node)
        ):
            raise ValueError("Invalid configured node")
        tasks.append(
            dict(
                name=name,
                stage=stage,
                state=status,
                agent=agent,
                generation=generation,
                node=node,
            )
        )
    return dict(
        report,
        workspace=source._workspace,
        state=state,
        version=version,
        tasks=tasks,
        moreTasks=len(rows) > _TASKS,
        guidance=_GUIDANCE.get(
            state,
            "No pending intervention for this run. Check its latest revision before acting.",
        ),
    )
