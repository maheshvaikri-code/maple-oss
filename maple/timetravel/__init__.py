# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in synthetic procurement and workflow investigations (ADRs 265, 266).

See docs/time-travel.md for examples. Malformed arguments raise ValueError,
missing evidence raises LookupError and inconsistent history or conflicts
raise RuntimeError. Storage failures can propagate DurableError.
"""

from __future__ import annotations

from typing import Any, Dict

from maple.durable import Database

from ._scenario import DEFAULTS, STAGES
from ._store import Journal, _uuid
from ._timeline import WorkflowTimeline, export_history

__all__ = ["TimeTravel", "WorkflowTimeline", "export_history"]

_Record = Dict[str, Any]
_WORKFLOW = "procurement"
_VERSION = "1"
_KEY = "procurement-original"
_REVIEWER = "travel_reviewer"
_PLAN = [
    [
        {
            "name": stage,
            "policy": "pure",
            **({"approval": True} if stage == "draft" else {}),
        }
    ]
    for stage in STAGES
]


def _evidence(db: Database, tenant: str, uid: str) -> list[_Record]:
    # Read the entire completed run in one snapshot. A terminal Durable run
    # cannot advance again, so no worker lock is needed while indexing it.
    with db._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        cur.execute(
            """
            SELECT r.revision, r.payload, d.plan, r.principal, r.submission_key,
                   r.workflow, r.version, r.state, r.stage, r.cancellation
              FROM maple_v1.runs r JOIN maple_v1.definitions d
                   USING (workspace, workflow, version)
             WHERE r.workspace=%s AND r.run_id=%s
            """,
            (tenant, uid),
        )
        run = cur.fetchone()
        if not run:
            raise LookupError("Missing procurement run")
        revision, payload, plan, *binding = run
        if (
            binding != ["owner", _KEY, _WORKFLOW, _VERSION, "succeeded", 3, False]
            or plan != _PLAN
            or plan[-1][0]["approval"] is not True
            or payload != DEFAULTS
            or any(type(payload[k]) is not type(v) for k, v in DEFAULTS.items())
        ):
            raise RuntimeError("Expected completed procurement fixture")
        cur.execute(
            """
            SELECT stage, name, task_id, generation, agent_id, policy, state, output
              FROM maple_v1.tasks WHERE run_id=%s ORDER BY stage LIMIT 5
            """,
            (uid,),
        )
        tasks = cur.fetchall()
        if len(tasks) != len(STAGES):
            raise RuntimeError("Incomplete procurement stages")
        cur.execute(
            """
            SELECT revision, kind, stage, principal, task_id,
                   action, generation, agent_id
              FROM maple_v1.events WHERE run_id=%s ORDER BY revision LIMIT 32
            """,
            (uid,),
        )
        events = [tuple(row) for row in cur.fetchall()]

    return _verify(revision, tasks, events)


def _verify(
    revision: int, tasks: list[Any], events: list[tuple[Any, ...]]
) -> list[_Record]:
    expected: list[tuple[Any, ...]] = []

    def transition(kind: str, stage: int, principal: str = "owner") -> None:
        expected.append(
            (len(expected) + 1, kind, stage, principal, None, None, None, None)
        )

    transition("accepted", -1)
    frames = []
    for index, task in enumerate(tasks):
        stage, name, tid, generation, agent, policy, state, output = task
        if (
            (stage, name, policy, state) != (index, STAGES[index], "pure", "completed")
            or not 1 <= generation <= 3
            or not agent
        ):
            raise RuntimeError("Inconsistent procurement task")
        if name == "draft":
            transition("awaiting_approval", index)
            transition("approve", index, _REVIEWER)
        else:
            transition("queued", index)
        # A recovered lease leaves a claim without a completion. Only the
        # last generation may produce the output stored on the task.
        for attempt in range(1, generation + 1):
            offset = len(expected)
            if offset >= len(events) or not events[offset][-1]:
                raise RuntimeError("Missing claim")
            worker = agent if attempt == generation else events[offset][-1]
            expected.append(
                (offset + 1, "claimed", index, "owner", tid, name, attempt, worker)
            )
        expected.append(
            (
                len(expected) + 1,
                "completed",
                index,
                "owner",
                tid,
                name,
                generation,
                agent,
            )
        )
        frames.append(dict(stage=name, state=output))
    transition("succeeded", len(STAGES) - 1)
    if revision != len(expected) or events != expected:
        raise RuntimeError("Inconsistent procurement history")
    return frames


class TimeTravel:
    """Thread-safe investigator bound to a trusted private lab and one tenant."""

    def __init__(self, db: Database, tenant: str) -> None:
        self._journal = Journal(db, tenant)

    def install(self) -> None:
        """Initialize the separate append-only journal idempotently."""
        self._journal.install()

    def capture(self, run_id: str) -> _Record:
        """Index a completed native fixture once. Identical retries are safe."""
        frames = _evidence(self._journal.db, self._journal.tenant, _uuid(run_id))
        try:
            return self._journal.capture(run_id, frames, DEFAULTS)
        except ValueError as exc:
            raise RuntimeError("Invalid procurement outputs") from exc

    def history(self) -> list[_Record]:
        """Return detached records in commit order, up to 33 per tenant."""
        return self._journal.history()

    def replay(self, run_id: str, index: int) -> _Record:
        """Read checkpoint 0–3 without invoking handlers."""
        return self._journal.replay(run_id, index)

    def fork(
        self, run_id: str, digest: str, index: int, changes: _Record, request_id: str
    ) -> _Record:
        """Keep through index 0–2. Retry the same offline edits with the same UUID."""
        return self._journal.branch(run_id, digest, index, changes, request_id)

    def compare(self, left_id: str, right_id: str) -> _Record:
        """Compare a verified run with itself or one direct child using Observe."""
        from ._compare import compare

        left, right = _uuid(left_id), _uuid(right_id)
        records = {run["id"]: run for run in self.history()}
        return compare(self._journal.tenant, records[left], records[right])
