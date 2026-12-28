"""Read-only, workspace-bound durable run history for Studio."""

from __future__ import annotations

from base64 import b64decode, urlsafe_b64encode
from datetime import datetime
from typing import Any
from uuid import UUID

from tools._studio_data import StudioData

_STATES = {
    "all": None,
    "approval": "awaiting_approval",
    "uncertain": "needs_reconciliation",
}
_PAGE = 50
_EVENTS = 100


def _run_id(value: object) -> str:
    if not isinstance(value, str) or len(value) != 36 or str(UUID(value)) != value:
        raise ValueError("Expected a canonical run identifier")
    return value


def _cursor(queue: str, created: str, key: str) -> str:
    return urlsafe_b64encode(f"{queue}|{created}|{key}".encode()).decode("ascii")


def _boundary(queue: str, cursor: object) -> tuple[datetime | None, str]:
    if not isinstance(cursor, str) or len(cursor) > 128:
        raise ValueError("Invalid history cursor")
    if not cursor:
        return None, ""
    _, stamp, key = (
        b64decode(cursor, altchars=b"-_", validate=True).decode("ascii").split("|")
    )
    created = datetime.fromisoformat(stamp)
    if created.tzinfo is None or cursor != _cursor(queue, created.isoformat(), key):
        raise ValueError("Invalid history cursor")
    return created, _run_id(key)


def history(source: StudioData, body: object) -> dict[str, Any]:
    """Page by immutable creation time and run ID. A cursor never grants access."""
    if not isinstance(body, dict) or set(body) != {"queue", "cursor"}:
        raise ValueError("Expected queue and cursor")
    queue = body["queue"]
    if not isinstance(queue, str) or queue not in _STATES:
        raise ValueError("Invalid queue")
    before, after_id = _boundary(queue, body["cursor"])
    state = _STATES[queue]
    source._changes().current()
    with source._runtime._transaction() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            """
            WITH page AS (
                SELECT run_id, workflow, state, created_at
                  FROM maple_v1.runs
                 WHERE workspace=%s AND (%s::text IS NULL OR state=%s)
                   AND (%s::timestamptz IS NULL OR created_at<%s
                        OR (created_at=%s AND run_id>%s))
                 ORDER BY created_at DESC, run_id LIMIT %s
            )
            SELECT r.run_id, r.workflow, r.state, r.created_at,
                   t.name, t.stage, t.state, t.agent_id
              FROM page r LEFT JOIN maple_v1.tasks t USING(run_id)
             ORDER BY r.created_at DESC, r.run_id, t.stage, t.name
            """,
            (
                source._workspace,
                state,
                state,
                before,
                before,
                before,
                after_id,
                _PAGE + 1,
            ),
        )
        runs: list[dict[str, Any]] = []
        for (
            key,
            workflow,
            status,
            created,
            name,
            stage,
            task_state,
            agent,
        ) in cur.fetchall():
            if not runs or runs[-1]["id"] != key:
                if len(runs) == _PAGE:
                    last = runs[-1]
                    return {
                        "runs": runs,
                        "next": _cursor(queue, last["created"], last["id"]),
                    }
                runs.append(
                    dict(
                        id=key,
                        workflow=workflow,
                        state=status,
                        created=created.isoformat(),
                        tasks=[],
                    )
                )
            if name is not None:
                runs[-1]["tasks"].append(
                    dict(name=name, stage=stage, state=task_state, agent=agent)
                )
    return {"runs": runs, "next": ""}


def timeline(source: StudioData, body: object) -> dict[str, Any]:
    """Show the latest revisions without reasons, principals or task details."""
    if not isinstance(body, dict) or set(body) != {"id"}:
        raise ValueError("Expected a run identifier")
    key = _run_id(body["id"])
    source._changes().current()
    with source._runtime._transaction() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            """
            SELECT e.revision, e.kind, e.occurred_at
              FROM maple_v1.runs r JOIN maple_v1.events e USING(run_id)
             WHERE r.workspace=%s AND r.run_id=%s
             ORDER BY e.revision DESC LIMIT %s
            """,
            (source._workspace, key, _EVENTS + 1),
        )
        rows = cur.fetchall()
    events = [
        dict(revision=str(revision), kind=kind, at=at.isoformat())
        for revision, kind, at in reversed(rows[:_EVENTS])
    ]
    return {"events": events, "more": len(rows) > _EVENTS}
