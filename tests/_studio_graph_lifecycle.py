"""Local Studio releases with session-scoped authority and PostgreSQL runs."""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import re
import secrets
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import datetime
from threading import Lock
from typing import TYPE_CHECKING, Any

from maple.durable import Database, DurableError
from maple.durable.graph_runtime import (
    Deployment,
    grant_observer,
    install_dispatch,
    serve,
)
from tools._studio_data import StudioData
from tools._studio_ecosystem import Lab
from tools._studio_graph_components import default_writes as _writes
from tools._studio_graph_runtime import _ERRORS, _catalog, _status

if TYPE_CHECKING:
    from tools._studio_graph_components import Components

_Row = dict[str, Any]
_MAX_STARTS = 8
_CONTROL = {"version", "fingerprint", "revision", "key"}
_MAX_RELEASES = 8
_MAX_RUNS = 32
_FIELDS = {
    "overview": set(),
    "catalog": set(),
    "propose": {"version"},
    "decide": {"version", "fingerprint", "approve", "key"},
    "approve": {"runId", "decision", "key"},
    "submit": {"capability", "runId", "inputs"},
    "status": {"capability", "runId"},
}


for _action in ("disable", "enable", "pause", "resume", "replace", "retire"):
    _FIELDS[f"control-{_action}"] = _CONTROL
_FIELDS["control-rollback"] = _CONTROL | {"target", "targetRevision"}
_FIELDS["control-sweep"] = _CONTROL | {"runId"}
_FIELDS["control-resolve"] = _CONTROL | {"runId", "evidence"}


def _timed(row: _Row) -> _Row:
    """Graph progress is capped. Don't report partial windows as full durations."""
    events = row["events"]
    row["elapsedMs"] = None
    if events and events[0]["event"] == "submit":
        start = datetime.fromisoformat(events[0]["recorded"])
        for event in events:
            delta = datetime.fromisoformat(event["recorded"]) - start
            event["elapsedMs"] = round(delta.total_seconds() * 1000, 3)
        row["elapsedMs"] = events[-1]["elapsedMs"]
    return row


class _WorkerStop:
    """Stop at a transition boundary even when the launcher cannot signal."""

    def __init__(self, event: Any) -> None:
        self.event = event
        self.parent = multiprocessing.parent_process()

    def is_set(self) -> bool:
        return (
            self.parent is None
            or not self.parent.is_alive()
            or bool(self.event.is_set())
        )

    def wait(self, timeout: float) -> None:
        if not self.is_set():
            self.event.wait(timeout)


def _worker(
    db: Database,
    document: _Row,
    workspace: str,
    version: int,
    implementation: str,
    stop: Any,
    pin: _Row,
    attempt: int,
) -> None:
    from tools._studio_graph_components import execute

    item = Deployment(document, workspace, f"v{version}", implementation)
    graph = document["graph"]

    def handler(name: str, node: _Row) -> Any:
        values = _writes(node, graph["state"])

        def run(ctx: Any) -> _Row:
            result = execute(pin, name, dict(ctx.state))
            return values.copy() if result is None else result

        return run

    serve(
        db,
        item,
        f"studio-graph-{version}-{attempt}",
        {k: handler(k, v) for k, v in graph["nodes"].items()},
        _WorkerStop(stop),
        interval=0.2,
    )


@dataclass
class _Release:
    item: Deployment
    document: _Row
    simulation: int
    state: str = "pending"
    pin: _Row = field(default_factory=dict)
    worker: Any = None
    stop: Any = None
    admitting: bool = False
    starts: int = 0
    revision: int = 0

    @property
    def running(self) -> bool:
        return self.worker is not None and bool(self.worker.is_alive())

    def halt(self, *, closing: bool = False) -> bool:
        # serve() checks stop between transitions. Only teardown may force exit.
        if self.running:
            self.stop.set()
            self.worker.join(12)
            if closing and self.running:
                self.worker.kill()
                self.worker.join(5)
        return not self.running


class Lifecycle:
    """Serialize releases and admission within a private execution environment.

    Only acquire the lab meter lock inside the lifecycle lock. Graph history
    operations take the meter lock themselves. Runs live solely in PostgreSQL.
    """

    def __init__(
        self,
        owner: Database,
        stack: ExitStack,
        tenant: str,
        workspace: str,
        environment: str,
        approval_key: str,
        *,
        execution: Database | None = None,
        reopened: bool = False,
    ) -> None:
        if (
            environment not in ("development", "staging")
            or not owner.unix_sock
            or owner.host
            or owner.database != "workflows"
            or not approval_key
            or not approval_key.isascii()
        ):
            raise ValueError("Expected a private lab and independent approval key")
        self._source = owner
        self._persistent = execution is not None
        if execution is not None:
            if (
                not execution.unix_sock
                or execution.unix_sock == owner.unix_sock
                or execution.host
                or execution.database != "workflows"
            ):
                raise ValueError("Expected a separate private execution database")
            owner = execution
        elif reopened:
            raise ValueError("Recovery requires a separate execution database")
        self._owner = owner
        self._scope = (tenant, workspace)
        self._environment = environment
        self._key = approval_key
        self._stack = stack.enter_context(ExitStack())
        self._lock = Lock()
        self._releases: dict[int, _Release] = {}
        self._approved: dict[str, Deployment] = {}
        self._components: Components | None = None
        self._operator = replace(owner, user="graph_operator")
        self._sender = replace(owner, user="graph_sender")
        self._reader = replace(owner, user="graph_reader")
        self._approver = replace(owner, user="graph_approver")
        self._pins: dict[int, tuple[int, str]] = {}
        if reopened:
            self._recover(workspace)
            return
        install_dispatch(owner)
        with owner._transaction() as cur:
            if self._persistent:
                cur.execute(
                    "CREATE TABLE public.studio_pins (version bigint PRIMARY KEY, "
                    "simulation bigint NOT NULL, fingerprint text NOT NULL)"
                )
            cur.execute("CREATE ROLE graph_sender LOGIN")
            cur.execute("CREATE ROLE graph_reader LOGIN")
            cur.execute("CREATE ROLE graph_operator LOGIN")
            cur.execute("CREATE ROLE graph_approver LOGIN")
            cur.execute("CREATE ROLE graph_worker LOGIN")
            cur.execute(
                "GRANT SELECT(workspace,cap,rid,submitter,request_id) "
                "ON maple_v1.guard_runs TO graph_reader"
            )
        owner.grant(self._operator.user, workspace, "operator")
        owner.grant(self._sender.user, workspace, "submitter")
        owner.grant(self._approver.user, workspace, "approver")

    def _recover(self, workspace: str) -> None:
        """Fence the old session before exposing any listener or starting workers."""
        with self._owner._transaction() as cur:
            cur.execute(
                "SELECT count(*) FROM pg_catalog.pg_roles WHERE rolcanlogin AND "
                "rolname IN ('graph_sender','graph_worker','graph_operator',"
                "'graph_reader','graph_approver')"
            )
            if cur.fetchone()[0] != 5:
                raise ValueError("Incomplete graph roles")
            cur.execute(
                "SELECT 1 FROM maple_v1.guard_plans p WHERE p.workspace=%s AND "
                "NOT EXISTS (SELECT FROM public.studio_pins s WHERE "
                "s.fingerprint=p.fingerprint AND "
                "split_part(p.cap,'@',2)='v'||s.version) LIMIT 1",
                (workspace,),
            )
            if cur.fetchone():
                raise ValueError("Incomplete graph pins. Restore a consistent copy.")
            cur.execute("SELECT version,simulation,fingerprint FROM public.studio_pins")
            self._pins = {v: (sim, pin) for v, sim, pin in cur.fetchall()}
            cur.execute(
                "DELETE FROM maple_v1.grants WHERE workspace=%s AND "
                "principal IN ('graph_worker','graph_reader')",
                (workspace,),
            )
            cur.execute(
                "UPDATE maple_v1.agents SET expires_at=clock_timestamp() "
                "WHERE workspace=%s AND principal='graph_worker'",
                (workspace,),
            )
            # A binding may have been approved but not consumed yet. Retain the
            # exact visit, require a new decision, and never requeue an intent.
            cur.execute(
                """
                WITH reset AS (
                    UPDATE maple_v1.guard_runs
                       SET expires=clock_timestamp(), holder=NULL, incarnation=NULL,
                           reviewer=NULL, approved_until=NULL,
                           request_id=CASE WHEN binding IS NOT NULL AND intent IS NULL
                                           THEN gen_random_uuid()::text END,
                           state=CASE
                               WHEN intent IS NOT NULL THEN 'needs_reconciliation'
                               WHEN binding IS NOT NULL THEN 'awaiting_approval'
                               ELSE 'ready' END
                     WHERE workspace=%s AND submitter='graph_sender'
                       AND state IN ('leased','awaiting_approval','ready')
                    RETURNING workspace,rid,generation,state
                )
                INSERT INTO maple_v1.guard_events(workspace,rid,generation,event,actor)
                SELECT workspace,rid,generation,
                       CASE WHEN state='needs_reconciliation' THEN 'uncertain'
                            ELSE state END,session_user FROM reset
                """,
                (workspace,),
            )

    def _bindings(self) -> Components:
        if self._components is None:
            from tools._studio_graph_components import Components

            self._components = Components()
        return self._components

    def request(self, source: StudioData, body: _Row) -> _Row:
        """Dispatch an exact command from a project-scoped Studio session."""
        lab = getattr(getattr(source, "lab_graph", None), "__self__", None)
        role = source.role
        runtime = source._runtime
        if (
            role not in ("author", "reviewer")
            or not isinstance(lab, Lab)
            or (source._tenant, source._workspace) != self._scope
            or lab.scope != self._scope
            or runtime.unix_sock != self._source.unix_sock
            or runtime.database != self._source.database
        ):
            raise PermissionError
        op = body.get("op") if type(body) is dict else None
        if type(op) is str and op.startswith("component-"):
            with self._lock:
                if op == "component-test":
                    if role != "author":
                        raise PermissionError
                    version = body.get("version")
                    if type(version) is int and version in self._releases:
                        return dict(
                            error="Save a new version to change frozen bindings."
                        )
                return self._bindings().request(lab, role, body)
        if (
            type(op) is not str
            or op not in _FIELDS
            or body.keys() - {"op"} != _FIELDS[op]
        ):
            return dict(error="Check the graph operation and fields.")
        if op in ("propose", "submit") and role != "author":
            raise PermissionError
        if op in ("approve", "decide") or op.startswith("control-"):
            if role != "reviewer":
                raise PermissionError
            key = body["key"]
            if (
                type(key) is not str
                or not key.isascii()
                or not secrets.compare_digest(self._key, key)
            ):
                return dict(error="Check the graph approval key.")
        if "version" in body and (
            type(body["version"]) is not int or not 1 <= body["version"] <= 2**63 - 1
        ):
            return dict(error="Select a saved version.")
        if "runId" in body and (
            type(body["runId"]) is not str
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", body["runId"])
        ):
            return dict(error=_ERRORS["INVALID_REQUEST"])
        try:
            with self._lock:
                return self._dispatch(lab, role, op, body)
        except DurableError as exc:
            if exc.code == "FORBIDDEN":
                raise PermissionError from exc
            if exc.code == "INVALID_RECOVERY":
                return dict(error="Only expired leases with effects can be swept.")
            if exc.code == "INVALID_RESOLUTION":
                return dict(error="Refresh and choose a run awaiting reconciliation.")
            if exc.code == "BUDGET":
                return dict(
                    error="Work paused or budget exhausted. Check the project budget."
                )
            if exc.code == "RUN_LIMIT":
                return dict(error="Run history full. Start a new lab.")
            return dict(
                error=_ERRORS.get(
                    exc.code, "Refresh the queue and check the run ID before retrying."
                )
            )

    def _dispatch(self, lab: Lab, role: str, op: str, body: _Row) -> _Row:
        author = role == "author"
        if op.startswith("control-"):
            problem = self._control(op, body)
            if problem:
                return dict(error=problem)
        if op == "catalog":
            return dict(
                canSubmit=author,
                deployments=[_catalog(i) for i in self._approved.values()],
            )
        if op == "propose":
            problem = self._propose(lab, body["version"])
            if problem:
                return dict(error=problem)
        if op == "decide":
            version = body["version"]
            release = self._releases.get(version)
            if (
                not release
                or release.state != "pending"
                or body["fingerprint"] != release.item.plan.fingerprint
                or type(body["approve"]) is not bool
            ):
                return dict(error="Refresh and select a pending release.")
            if body["approve"]:
                self._install(version, release)
            release.state = "approved" if body["approve"] else "rejected"
        if op in ("submit", "status"):
            cap = body["capability"]
            if type(cap) is not str or cap not in self._approved:
                return dict(error="Choose a registered version.")
            item = self._approved[cap]
            rid = body["runId"]
            if op == "submit":
                release = next(r for r in self._releases.values() if r.item is item)
                if (
                    not release.admitting
                    or not release.running
                    or release.stop.is_set()
                ) and self._index().get(rid) != cap:
                    return dict(error="Submissions blocked. Check worker controls.")
                self._submit(lab, item, rid, body["inputs"])
            data = self._reader.call(
                "graph_progress", item.workspace, cap, item.plan.fingerprint, rid
            )
            return _timed(_status(item, data, rid))
        if op == "approve":
            rid = body["runId"]
            decision = body["decision"]
            cap = self._index().get(rid)
            if (
                not cap
                or cap not in self._approved
                or type(decision) is not str
                or not re.fullmatch("[a-f0-9-]{36}", decision)
            ):
                return dict(error="Refresh and select a pending approval.")
            self._approved[cap].plan.approve(self._approver, rid, decision)
        runs = self._runs(author)
        workers = [r for r in self._releases.values() if r.state == "approved"]
        completed = [r for r in runs if r["state"] == "completed"]
        durations = [r["elapsedMs"] for r in completed if r["elapsedMs"] is not None]
        return dict(
            canSubmit=author,
            runs=runs,
            metrics=dict(
                runs=len(runs),
                workers=len(workers),
                running=sum(r.running for r in workers),
                completed=len(completed),
                failed=sum(r["state"] == "failed" for r in runs),
                awaitingApproval=sum(r["state"] == "awaiting_approval" for r in runs),
                reconciliation=sum(r["state"] == "needs_reconciliation" for r in runs),
                meanCompletedMs=(
                    round(sum(durations) / len(durations), 3) if durations else None
                ),
                measured=len(durations),
            ),
            releases=[
                dict(
                    version=v,
                    name=r.document["graph"]["name"],
                    capability=r.item.capability,
                    simulation=r.simulation,
                    state=r.state,
                    recovering=r.state == "pending" and v in self._pins,
                    admitting=r.admitting,
                    running=r.running,
                    starts=r.starts,
                    startLimit=_MAX_STARTS,
                    revision=r.revision,
                    evidence=deepcopy(r.pin.get("evidence")),
                    fingerprint=r.item.plan.fingerprint,
                )
                for v, r in reversed(self._releases.items())
            ],
        )

    def _propose(self, lab: Lab, version: int) -> str | None:
        if version in self._releases:
            return None
        if len(self._releases) >= _MAX_RELEASES:
            return "Release history full. Start a new lab."
        history = lab.graph_request(*self._scope, "author", dict(op="list"))
        original = self._pins.get(version)
        simulation = next(
            (
                run["id"]
                for run in history.get("runs", [])
                if run["version"] == version
                and (original is None or run["id"] == original[0])
                and run["status"] in ("completed", "interrupted")
            ),
            None,
        )
        if simulation is None:
            return "Simulate this saved version before requesting review."
        doc = lab.graph_request(
            *self._scope, "author", dict(op="get", version=version)
        ).get("document")
        if not doc or doc["graph"].get("max_steps", 100) > 256:
            return "Choose a saved graph with at most 256 steps."
        try:
            pin = deepcopy(self._bindings().pin(lab, version, doc))
        except ValueError as exc:
            return str(exc)
        # Include the original route order, positions and simulation in the pin.
        evidence = json.dumps(
            [self._scope, self._environment, version, simulation, doc, pin]
        ).encode()
        implementation = "offline-v1-" + hashlib.sha256(evidence).hexdigest()
        item = Deployment(doc, self._scope[1], f"v{version}", implementation)
        if original and item.plan.fingerprint != original[1]:
            return "Restore the original tested bindings or save a new version."
        self._releases[version] = _Release(item, doc, simulation, pin=pin)
        return None

    def _install(self, version: int, release: _Release) -> None:
        item = release.item
        if self._persistent and version not in self._pins:
            # Reserve the reviewed identity before define. A crash between
            # commits permits only that exact proposal to finish installation.
            with self._owner._transaction() as cur:
                cur.execute(
                    "INSERT INTO public.studio_pins VALUES (%s,%s,%s)",
                    (version, release.simulation, item.plan.fingerprint),
                )
            self._pins[version] = (release.simulation, item.plan.fingerprint)
        item.define(self._owner)
        grant_observer(self._owner, self._reader.user, item)
        self._owner.grant("graph_worker", item.workspace, "worker", item.capability)
        self._start(version, release)
        self._stack.callback(release.halt, closing=True)
        self._approved[item.capability] = item
        release.admitting = True
        release.revision += 1

    def _start(self, version: int, release: _Release) -> None:
        item = release.item
        ctx = multiprocessing.get_context("spawn")
        stop = ctx.Event()
        db = replace(self._owner, user="graph_worker")
        worker = ctx.Process(
            target=_worker,
            args=(
                db,
                release.document,
                item.workspace,
                version,
                item.implementation,
                stop,
                release.pin,
                release.starts + 1,
            ),
        )
        try:
            worker.start()
        except OSError as exc:
            raise DurableError("WORKER_UNAVAILABLE") from exc
        release.worker, release.stop = worker, stop
        release.starts += 1

    def _control(self, op: str, body: _Row) -> str | None:
        version = body["version"]
        release = self._releases.get(version)
        if (
            not release
            or release.state != "approved"
            or body["fingerprint"] != release.item.plan.fingerprint
            or type(body["revision"]) is not int
            or body["revision"] != release.revision
        ):
            return "Refresh workers and select an approved version."
        item = release.item
        if op == "control-disable":
            release.admitting = False
        elif op == "control-enable":
            if not release.running or release.stop.is_set():
                return "Resume the worker before enabling submissions."
            release.admitting = True
        elif op == "control-pause":
            if release.starts >= _MAX_STARTS:
                return "Pause would exhaust worker starts. Disable submissions instead."
            if not release.halt():
                return "Worker still stopping. Refresh before continuing."
        elif op in ("control-resume", "control-replace"):
            if release.starts >= _MAX_STARTS:
                return "Worker start limit reached. Start a new lab."
            if op == "control-resume" and release.running:
                return "Worker already running."
            if not release.halt():
                return "Worker still stopping. Refresh before continuing."
            self._start(version, release)
        elif op == "control-rollback":
            target = body["target"]
            older = self._releases.get(target) if type(target) is int else None
            if (
                not older
                or target >= version
                or older.state != "approved"
                or type(body["targetRevision"]) is not int
                or body["targetRevision"] != older.revision
                or older.document["graph"]["name"] != release.document["graph"]["name"]
                or not older.running
                or older.stop.is_set()
            ):
                return "Choose an earlier live version of this graph."
            # Only redirect new admissions. Each existing run retains its pin.
            older.admitting = True
            older.revision += 1
            release.admitting = False
        elif op == "control-retire":
            if release.admitting or any(
                r["capability"] == item.capability
                and r["state"] not in ("failed", "completed", "resolved")
                for r in self._runs(False)
            ):
                return (
                    "Disable submissions and finish outstanding runs before retirement."
                )
            if not release.halt():
                return "Worker still stopping. Refresh before continuing."
            item.plan.revoke(self._operator)
            release.state = "retired"
        elif op in ("control-sweep", "control-resolve"):
            rid = body["runId"]
            if self._index().get(rid) != item.capability:
                return "Select a run on this version."
            if op == "control-sweep":
                item.plan.sweep(self._operator, rid)
            else:
                evidence = body["evidence"]
                if type(evidence) is not str or not re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", evidence
                ):
                    return "Enter a valid evidence reference."
                item.plan.resolve(self._operator, rid, evidence)
        else:
            return "Unknown worker operation."
        release.revision += 1
        return None

    def _index(self) -> dict[str, str]:
        if not self._approved:
            return {}
        with self._reader._transaction() as cur:
            cur.execute(
                "SELECT rid,cap FROM maple_v1.guard_runs WHERE workspace=%s "
                "AND submitter=%s LIMIT %s",
                (self._scope[1], self._sender.user, _MAX_RUNS),
            )
            return dict(cur.fetchall())

    def _submit(self, lab: Lab, item: Deployment, rid: str, inputs: _Row) -> None:
        runs = self._index()
        if rid in runs:
            item.plan.submit(self._sender, rid, inputs)
            return
        with lab._lock:
            if len(runs) >= _MAX_RUNS:
                raise DurableError("RUN_LIMIT")
            if lab._paused or lab._count >= lab._quota:
                raise DurableError("BUDGET")
            try:
                item.plan.submit(self._sender, rid, inputs)
            except DurableError as exc:
                # Reserve on an ambiguous commit; retries find the durable ID.
                if exc.code in ("COMMIT_UNCONFIRMED", "DATABASE_ERROR"):
                    lab._count += 1
                raise
            lab._count += 1

    def _runs(self, author: bool) -> list[_Row]:
        if not self._approved:
            return []
        with self._reader._transaction() as cur:
            # graph_progress reads inside a volatile function. Use the same
            # snapshot for its state and the outer row's approval request ID.
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cur.execute(
                """
                SELECT r.rid,r.cap,r.request_id,
                       maple_v1.graph_progress(r.workspace,r.cap,p.pin,r.rid)
                  FROM maple_v1.guard_runs r
                  JOIN unnest(%s::text[],%s::text[]) p(cap,pin) ON r.cap=p.cap
                 WHERE r.workspace=%s AND r.submitter=%s
                 ORDER BY r.rid LIMIT %s
            """,
                (
                    list(self._approved),
                    [item.plan.fingerprint for item in self._approved.values()],
                    self._scope[1],
                    self._sender.user,
                    _MAX_RUNS,
                ),
            )
            rows = cur.fetchall()
        result = []
        for rid, cap, decision, data in rows:
            row = _status(self._approved[cap], data, rid)
            row["decision"] = (
                decision if not author and row["state"] == "awaiting_approval" else None
            )
            result.append(_timed(row))
        return sorted(result, key=lambda r: r["events"][-1]["seq"], reverse=True)
