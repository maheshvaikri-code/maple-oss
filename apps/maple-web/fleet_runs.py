"""Private synthetic worker queue. The host authenticates tenant and role.

Logical runs retain immutable native segments. Claim rows with SKIP LOCKED
while performing one bounded, local step. A crashed claim rolls back. Its
independently committed timeline key fences retries even across workers.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

from fleet_access import record_change

from maple.autonomy.workflow import (
    NodeHandler,
    NodeOutput,
    Workflow,
    WorkflowContext,
    WorkflowPause,
)
from maple.durable import Database
from maple.timetravel import WorkflowTimeline
from maple.timetravel._store import _uuid
from maple.timetravel._store_v2 import _hash, _json, _label

__all__ = ["Runs"]
_Record = dict[str, Any]
_TENANT_LIMIT = 100_000
_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS fleet_runs;
REVOKE ALL ON SCHEMA fleet_runs FROM PUBLIC;
CREATE TABLE IF NOT EXISTS fleet_runs.workers (
    tenant text NOT NULL, worker text NOT NULL, paused boolean NOT NULL DEFAULT false,
    heartbeat timestamptz NOT NULL DEFAULT clock_timestamp(),
    revision bigint NOT NULL DEFAULT 0, changed_by text,
    PRIMARY KEY (tenant,worker)
);
CREATE TABLE IF NOT EXISTS fleet_runs.jobs (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant text NOT NULL, id uuid NOT NULL, actor text NOT NULL,
    workflow text NOT NULL, revision text NOT NULL,
    status text NOT NULL CHECK (status IN
        ('queued','running','interrupted','completed','failed','pending')),
    tokens integer NOT NULL CHECK(tokens >= 0), inputs jsonb NOT NULL,
    worker text, digest text, parent uuid, origin jsonb, answer boolean,
    segments jsonb NOT NULL DEFAULT '[]',
    UNIQUE(tenant,id),
    FOREIGN KEY (tenant,parent) REFERENCES fleet_runs.jobs(tenant,id)
);
CREATE INDEX IF NOT EXISTS queue ON fleet_runs.jobs(tenant,seq)
    WHERE status IN ('queued','running');
CREATE INDEX IF NOT EXISTS recent ON fleet_runs.jobs(tenant,actor,seq DESC);
CREATE TABLE IF NOT EXISTS fleet_runs.requests (
    tenant text NOT NULL, key_hash text NOT NULL, intent_hash text NOT NULL,
    id uuid NOT NULL, actor text NOT NULL, action text NOT NULL,
    reviewed_digest text, approved boolean,
    created timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(tenant,key_hash),
    FOREIGN KEY (tenant,id) REFERENCES fleet_runs.jobs(tenant,id)
);
CREATE INDEX IF NOT EXISTS reviews ON fleet_runs.requests(tenant,id,created DESC)
    WHERE action='decide';
"""
_FIELDS = "id actor workflow status digest parent tokens worker".split()
_METADATA = ["timestamp_ms", "score", "approved"]


def _summary(job: _Record) -> _Record:
    latest = job["segments"][-1] if job["segments"] else {}
    return {field: job[field] for field in _FIELDS} | {
        field: latest.get(field) for field in _METADATA
    }


def _job(cur: Any, tenant: str, uid: str) -> _Record:
    cur.execute(
        "SELECT to_jsonb(j) FROM fleet_runs.jobs j WHERE tenant=%s AND id=%s",
        (_label(tenant), _uuid(uid)),
    )
    row = cur.fetchone()
    if not row:
        raise LookupError("unknown run")
    result: _Record = row[0]
    return result


def _one_step(graph: Workflow) -> Workflow:
    """Yield *before* the next handler, preserving real review pauses."""
    if graph._subworkflows:
        raise ValueError("nested workflows unsupported")
    # A native fan-out and its siblings commit as a single step. Never
    # allow a parallel interrupt to broadcast one approval across siblings.
    fan_out = set(graph._parallel_edges)
    for branches, _ in graph._parallel_edges.values():
        fan_out.update(branches)
    start: int | None = None

    def bounded(handler: NodeHandler) -> NodeHandler:
        def invoke(ctx: WorkflowContext) -> NodeOutput:
            nonlocal start
            if start is None:
                start = ctx.step_count
            if start != ctx.step_count:
                raise WorkflowPause({"checkpoint": True})
            if ctx.node_name in fan_out:
                try:
                    return handler(ctx)
                except WorkflowPause as exc:
                    raise ValueError("review requires a separate node") from exc
            return handler(ctx)

        return invoke

    graph._nodes = {key: bounded(handler) for key, handler in graph._nodes.items()}
    return graph


class Runs:
    """Thread-safe with fixed, trusted offline registrations and pure handlers."""

    def __init__(self, db: Database, registry: dict[str, _Record]) -> None:
        if not db.unix_sock or db.host:
            raise ValueError("expected private simulation database")
        self.db = db
        self.registry = {k: dict(v) for k, v in registry.items()}

    def install(self) -> None:
        """Initialize the private timeline and queue on a disposable database."""
        WorkflowTimeline(self.db, "lab", "installer", role="archivist").install()
        with self.db._transaction() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(268,0)")
            cur.execute(_SCHEMA)

    def history(self, tenant: str) -> list[_Record]:
        """Most recent 200 jobs, newest first."""
        with self.db._transaction() as cur:
            cur.execute(
                """SELECT id::text,actor,workflow,status,digest,parent::text,
                        tokens,worker,(segments->-1->>'timestamp_ms')::bigint,
                        (segments->-1->>'score')::int,(segments->-1->>'approved')::boolean
                        FROM fleet_runs.jobs WHERE tenant=%s
                        ORDER BY seq DESC LIMIT 200""",
                (_label(tenant),),
            )
            return [dict(zip(_FIELDS + _METADATA, row)) for row in cur.fetchall()]

    def context(self, tenant: str, actor: str) -> _Record:
        """Read the latest submission or branch inputs for this actor."""
        with self.db._transaction() as cur:
            cur.execute(
                """SELECT inputs FROM fleet_runs.jobs
                WHERE tenant=%s AND actor=%s ORDER BY seq DESC LIMIT 1""",
                (_label(tenant), _label(actor)),
            )
            row = cur.fetchone()
            result: _Record = row[0] if row else {}
            return result

    def _frames(self, job: _Record) -> tuple[list[_Record], dict[int, _Record]]:
        reader = WorkflowTimeline(self.db, job["tenant"], job["actor"])
        frames: list[_Record] = []
        origins: dict[int, _Record] = {}
        before_review = True
        for ref in job["segments"]:
            record = reader.get(ref["id"])
            if record["digest"] != ref["digest"]:
                raise RuntimeError("segment changed")
            for index, frame in enumerate(record["payload"]["frames"]):
                if before_review and frame["status"] == "running":
                    origins[len(frames)] = dict(ref, index=index)
                frames.append(frame)
            if ref["status"] == "interrupted":
                before_review = False
        return frames, origins

    def get(self, tenant: str, uid: str) -> _Record:
        """Inspect native snapshots without calling any factory."""
        with self.db._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            job = _job(cur, tenant, uid)
            cur.execute(
                """SELECT actor,approved,reviewed_digest FROM fleet_runs.requests
                        WHERE tenant=%s AND id=%s AND action='decide'
                        ORDER BY created DESC LIMIT 1""",
                (tenant, uid),
            )
            row = cur.fetchone()
        frames, origins = self._frames(job)
        if job["status"] == "pending":
            origins = {}
        return dict(
            _summary(job),
            frames=frames,
            branchable=[0] if 0 in origins and frames[0]["step_count"] == 0 else [],
            decision=(
                dict(actor=row[0], approved=row[1], digest=row[2]) if row else None
            ),
            segments=job["segments"],
            rerunnable=list(origins),
        )

    def submit(
        self, tenant: str, actor: str, workflow: str, context: _Record, key: str
    ) -> _Record:
        """Enqueue a validated run. Reuse the same key for redelivery."""
        if type(context) is not dict:
            raise ValueError("expected context")
        return self._request(
            tenant,
            actor,
            key,
            "submit",
            dict(workflow=_label(workflow), inputs=context),
        )

    def decide(
        self, tenant: str, actor: str, uid: str, digest: str, approved: bool, key: str
    ) -> _Record:
        """Enqueue an independent review answer for the exact pending checkpoint."""
        if type(approved) is not bool:
            raise ValueError("expected boolean")
        # The submitter is immutable. Raise outside the database wrapper,
        # which translates OSError subclasses including PermissionError.
        with self.db._transaction() as cur:
            submitter = _job(cur, tenant, uid)["actor"]
        if submitter == actor:
            raise PermissionError("independent reviewer required")
        return self._request(
            tenant,
            actor,
            key,
            "decide",
            dict(uid=_uuid(uid), digest=_label(digest), approved=approved),
        )

    def branch(
        self,
        tenant: str,
        actor: str,
        uid: str,
        digest: str,
        index: int,
        changes: _Record,
        key: str,
    ) -> _Record:
        """Edit at initial input or rerun a pre-review running frame unchanged."""
        if (
            type(index) is not int
            or type(changes) is not dict
            or (changes and index != 0)
        ):
            raise ValueError("invalid branch")
        return self._request(
            tenant,
            actor,
            key,
            "branch",
            dict(uid=_uuid(uid), digest=_label(digest), index=index, changes=changes),
        )

    def _request(
        self, tenant: str, actor: str, key: str, action: str, data: _Record
    ) -> _Record:
        token = _hash(_label(key))
        intent = _hash(
            _json(dict(actor=_label(actor), action=action, data=data), sort=True)
        )
        with self.db._transaction() as cur:
            # Serialize budget reservations and idempotency checks per tenant.
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cur.execute(
                "SELECT pg_advisory_xact_lock(269,hashtext(%s))", (_label(tenant),)
            )
            cur.execute(
                """SELECT id::text,intent_hash FROM fleet_runs.requests
                         WHERE tenant=%s AND key_hash=%s""",
                (tenant, token),
            )
            if row := cur.fetchone():
                if row[1] != intent:
                    raise RuntimeError("conflicting request")
                return _summary(_job(cur, tenant, row[0]))
            if action != "submit":
                uid = data["uid"]
                cur.execute(
                    "SELECT id FROM fleet_runs.jobs WHERE tenant=%s AND id=%s "
                    "FOR UPDATE",
                    (tenant, uid),
                )
                job = _job(cur, tenant, uid)
                if job["digest"] != data["digest"] or job["status"] == "pending":
                    raise RuntimeError("stale or uncertain checkpoint")
            if action == "decide":
                if job["status"] != "interrupted":
                    raise RuntimeError("not awaiting review")
                cur.execute(
                    """UPDATE fleet_runs.jobs SET status='queued',answer=%s
                       WHERE tenant=%s AND id=%s""",
                    (data["approved"], tenant, uid),
                )
            else:
                uid = self._enqueue(
                    cur, tenant, actor, data, job if action == "branch" else None
                )
            cur.execute(
                """INSERT INTO fleet_runs.requests
                (tenant,key_hash,intent_hash,id,actor,action,reviewed_digest,approved)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    tenant,
                    token,
                    intent,
                    uid,
                    actor,
                    action,
                    data.get("digest"),
                    data.get("approved"),
                ),
            )
            return _summary(_job(cur, tenant, uid))

    def _estimate(self, name: str, inputs: _Record) -> int:
        if name not in self.registry:
            raise ValueError("unknown workflow")
        spec = self.registry[name]
        spec["validate"](inputs)
        tokens = spec["cost"](inputs)
        if (
            type(tokens) is not int
            or type(spec["budget"]) is not int
            or not 0 <= tokens <= spec["budget"]
        ):
            raise ValueError("invalid or excessive cost")
        return tokens

    def _enqueue(
        self, cur: Any, tenant: str, actor: str, data: _Record, parent: _Record | None
    ) -> str:
        origin = None
        if parent:
            name = parent["workflow"]
            spec = self.registry.get(name)
            if not spec or spec["revision"] != parent["revision"]:
                raise RuntimeError("workflow revision unavailable")
            frames, origins = self._frames(parent)
            if data["changes"] and frames[0]["step_count"] != 0:
                raise ValueError("cannot edit derived state")
            if data["index"] not in origins or data["changes"].keys() - set(
                spec["editable"]
            ):
                raise ValueError("invalid branch")
            origin = _json(dict(origins[data["index"]], changes=data["changes"]))
            inputs = {**parent["inputs"], **data["changes"]}
        else:
            name, inputs = data["workflow"], data["inputs"]
        tokens = self._estimate(name, inputs)
        cur.execute(
            "SELECT coalesce(sum(tokens),0),count(*) FROM fleet_runs.jobs "
            "WHERE tenant=%s",
            (tenant,),
        )
        spent, count = cur.fetchone()
        if spent + tokens > _TENANT_LIMIT or count >= 10000:
            raise RuntimeError("tenant limit reached")
        uid = str(uuid4())
        cur.execute(
            """INSERT INTO fleet_runs.jobs
           (tenant,id,actor,workflow,revision,status,tokens,inputs,parent,origin)
           VALUES (%s,%s,%s,%s,%s,'queued',%s,%s,%s,%s)""",
            (
                tenant,
                uid,
                actor,
                name,
                self.registry[name]["revision"],
                tokens,
                _json(inputs),
                data.get("uid"),
                origin,
            ),
        )
        return uid

    def _execute(self, job: _Record, worker: str) -> _Record:
        name = job["workflow"]
        spec = self.registry.get(name)
        if (
            not spec
            or spec["revision"] != job["revision"]
            or self._estimate(name, job["inputs"]) != job["tokens"]
        ):
            raise RuntimeError("dispatch policy changed")
        if len(job["segments"]) >= 64:
            raise RuntimeError("segment limit reached")
        key = f"fleet:{job['id']}:{len(job['segments'])}"
        reader = WorkflowTimeline(self.db, job["tenant"], worker)
        try:
            prior = reader.lookup(key)
        except LookupError:
            actor = worker
        else:
            if prior["pending"]:
                raise RuntimeError("incomplete reservation")
            # Re-present the exact original intent to the timeline's
            # idempotency check before accepting an orphaned completion.
            actor = prior["actor"]
        timeline = WorkflowTimeline(self.db, job["tenant"], actor, role="runner")
        timeline.register(
            name,
            spec["revision"],
            lambda model: _one_step(spec["factory"](model)),
            editable=spec["editable"],
        )
        if job["segments"]:
            last = job["segments"][-1]
            return timeline.resume(last["id"], last["digest"], job["answer"], key=key)
        if origin := job["origin"]:
            return timeline.fork(
                origin["id"],
                origin["digest"],
                origin["index"],
                origin["changes"],
                key=key,
            )
        return timeline.run(name, job["inputs"], key=key)

    def workers(self, tenant: str) -> list[_Record]:
        with self.db._transaction() as cur:
            cur.execute(
                """SELECT worker,paused,revision,heartbeat,changed_by,
                   clock_timestamp() - heartbeat > interval '15 seconds'
                FROM fleet_runs.workers WHERE tenant=%s ORDER BY worker LIMIT 100""",
                (_label(tenant),),
            )
            return [
                dict(
                    worker=w,
                    paused=p,
                    revision=r,
                    heartbeat=t.isoformat(),
                    changedBy=a,
                    stale=s,
                )
                for w, p, r, t, a, s in cur.fetchall()
            ]

    def dispatch(
        self, tenant: str, actor: str, worker: str, paused: bool, revision: int
    ) -> None:
        """Wait for an existing step, then change claims in the same tenant."""
        if (
            type(paused) is not bool
            or type(revision) is not int
            or not 0 <= revision < 2**53
        ):
            raise ValueError("invalid control")
        with self.db._transaction() as cur:
            cur.execute(
                """UPDATE fleet_runs.workers
                SET paused=%s, revision=revision+1, changed_by=%s
                WHERE tenant=%s AND worker=%s AND revision=%s AND paused<>%s
                RETURNING revision""",
                (
                    paused,
                    _label(actor),
                    _label(tenant),
                    _label(worker),
                    revision,
                    paused,
                ),
            )
            if not cur.fetchone():
                raise RuntimeError("stale worker state")
            record_change(
                cur,
                tenant,
                actor,
                "pause" if paused else "resume",
                worker,
                revision + 1,
            )

    def advance(self, tenant: str, worker: str) -> _Record | None:
        """Claim one ready step. Uncertain dispatches are held without redispatch."""
        _label(worker)
        if any(spec.get("tenant", tenant) != tenant for spec in self.registry.values()):
            raise PermissionError("worker registry tenant mismatch")
        failure = None
        with self.db._transaction() as cur:
            # Hold the row lock through the step. A concurrent pause takes
            # effect before the next claim and never cancels in-flight work.
            cur.execute(
                """INSERT INTO fleet_runs.workers (tenant,worker)
                VALUES (%s,%s) ON CONFLICT (tenant,worker) DO UPDATE
                SET heartbeat=clock_timestamp()
                WHERE fleet_runs.workers.heartbeat <
                    clock_timestamp() - interval '3 seconds'""",
                (_label(tenant), worker),
            )
            cur.execute(
                """SELECT paused FROM fleet_runs.workers
                         WHERE tenant=%s AND worker=%s FOR SHARE""",
                (tenant, worker),
            )
            if cur.fetchone()[0]:
                return None
            cur.execute(
                """SELECT to_jsonb(j) FROM fleet_runs.jobs j
              WHERE tenant=%s AND status IN ('queued','running')
              ORDER BY seq LIMIT 1 FOR UPDATE SKIP LOCKED""",
                (_label(tenant),),
            )
            row = cur.fetchone()
            if not row:
                return None
            job = row[0]
            try:
                result = self._execute(job, worker)
            except (RuntimeError, ValueError, LookupError) as exc:
                status = "pending"
                failure = exc
            else:
                frames = result["payload"]["frames"]
                status = frames[-1]["status"]
                # A native pause at the same step is always human, even if its
                # payload resembles the synthetic boundary.
                if (
                    status == "interrupted"
                    and frames[-1]["step_count"] > frames[0]["step_count"]
                ):
                    status = "running"
                worker = result["actor"]
                job["digest"] = result["digest"]
                state = frames[-1]["state"] if status == "completed" else {}
                score, approved = state.get("score"), state.get("approved")
                job["segments"].append(
                    dict(
                        id=result["id"],
                        digest=result["digest"],
                        worker=worker,
                        status=status,
                        score=(
                            score
                            if type(score) is int and 0 <= score <= 10000
                            else None
                        ),
                        approved=approved if type(approved) is bool else None,
                        timestamp_ms=int(frames[-1]["updated_at"] * 1000),
                    )
                )
            cur.execute(
                """UPDATE fleet_runs.jobs SET status=%s,worker=%s,digest=%s,
                segments=%s,answer=NULL WHERE tenant=%s AND id=%s""",
                (
                    status,
                    worker,
                    job["digest"],
                    json.dumps(job["segments"]),
                    tenant,
                    job["id"],
                ),
            )
            summary = _summary(_job(cur, tenant, job["id"]))
        if failure:
            raise RuntimeError("uncertain step held") from failure
        return summary
