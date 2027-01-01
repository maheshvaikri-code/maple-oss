"""A single, disposable Studio workspace. Never attach to a deployed service."""

from __future__ import annotations

import importlib
import importlib.util
import time
from collections import deque
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Any
from uuid import uuid4

from maple import Agent, Config, Message
from maple.agent_harness.workspace import HarnessWorkspace, WorkspaceConflict
from maple.connect import connector_inventory
from maple.designer.studio import DesignerError, Studio
from maple.discovery.registry import AgentRegistry
from maple.durable import Database
from maple.observe import Event, Ledger, usage
from tools import _studio_graph_threads as threads
from tools._studio_catalog import catalog
from tools._studio_directory import Conflict
from tools._studio_exercises import Exercises
from tools._studio_fleet import Fleet
from tools._studio_intelligence import Intelligence
from tools._studio_placement import advance, initial
from tools._studio_sandbox import sandbox
from tools._workspace_agents import execute

_Row = dict[str, Any]
_AGENT = {
    "configure",
    "prompt",
    "rollback",
    "ingest",
    "search",
    "remember",
    "recall",
    "run",
}
_EXERCISES = {
    "replay",
    "branch",
    "compare",
    "team",
    "connectors",
    "backup",
    "restore",
    "readiness",
}
_APPS = {"bot", "workspace", "web", "network"}
_FEATURES = {
    "applications": _APPS | {"applications"},
    "scheduling": {"pool", "schedule", "advance", "placement"},
    "staging": {"deploy", "smoke"},
}
_WORK = _APPS | {
    "advance",
    "run",
    "team",
    "applications",
    "protocol",
    "placement",
    "branch",
    "evaluate",
    "deploy",
    "smoke",
}
_LIMIT = 256


def _protocol() -> _Row:
    registry = AgentRegistry()
    registry.register_agent("echo", "Echo", ["pulse"]).unwrap()
    (peer,) = registry.find_agents_by_capability("pulse")
    url = "memory://studio-" + uuid4().hex
    worker = Agent(Config(agent_id=peer.agent_id, broker_url=url))
    sender = Agent(Config(agent_id="studio", broker_url=url))

    @worker.handler("PULSE")
    def respond(message: Message) -> Message:
        return Message("ACK", payload=message.payload)

    @sender.handler("ACK")
    def record(message: Message) -> None:
        # The normal inbox sees the same correlated reply as request().
        if message.sender != peer.agent_id:
            raise ValueError("Unexpected sender")

    try:
        worker.start()
        sender.start()
        request = Message("PULSE", receiver=peer.agent_id, payload={"probe": True})
        received = sender.request(request, timeout="2s").unwrap()
        if (received.sender, received.message_type, received.payload) != (
            "echo",
            "ACK",
            request.payload,
        ):
            raise RuntimeError("Unexpected reply")
        return dict(
            transport="In memory",
            discovered=peer.agent_id,
            request="PULSE",
            reply="ACK",
        )
    finally:
        sender.stop()
        worker.stop()


def _bounded(value: object, maximum: int) -> bool:
    return type(value) is int and 1 <= value <= maximum


def _placement(pool: _Row, limit: int, outage: bool, count: int = 5) -> _Row:
    hosts = {k: dict(tenant="lab", skill="square", slots=v) for k, v in pool.items()}
    policy = dict(hosts=hosts, quotas={"lab": limit}, attempts=2)
    jobs = [
        dict(id=f"job{i}", tenant="lab", skill="square", value=i)
        for i in range(1, count + 1)
    ]
    state = advance(initial(policy, jobs), list(hosts), {})
    waves = []
    for _ in range(count + 1):
        active = {j["id"]: j["host"] for j in state["jobs"] if j["status"] == "running"}
        if not active:
            break
        waves.append(active)
        failed = outage and len(waves) == 1
        state = advance(
            state,
            list(hosts),
            {k: not failed or v != "east" for k, v in active.items()},
        )
    return dict(
        waves=waves,
        quarantine=state["quarantine"],
        completed=sum(j["status"] == "done" for j in state["jobs"]),
        attempts=sum(j["attempt"] for j in state["jobs"]),
    )


def _applications(root: Path) -> _Row:
    # The host selects every fixture, including the mock peer and the local actors.
    bot = sandbox({"op": "bot", "question": "What is the returns policy?"})
    text, source, stages = execute(
        "red",
        "alice",
        "What is the returns policy?",
        [],
        "The returns policy requires an unused item and a receipt.",
        None,
        lambda _: None,
    )
    web = (
        _network(root, "access")
        if importlib.util.find_spec("mesh_host")
        else {"available": False}
    )
    return dict(
        bot=bot,
        workspace=dict(evidence=text, source=source, stages=stages),
        network=web,
    )


def _network(root: Path, topic: str) -> _Row:
    with TemporaryDirectory(dir=root) as tmp:
        host = importlib.import_module("mesh_host").Host(Path(tmp))
        host.relay.register("red", "pat", topic, "partner.test")
        job = host.relay.submit("red", "alice", str(uuid4()), topic)
        accepted = host.relay.accept("red", "pat", job["id"], 0, topic)
        pending = host.tick("red", job["id"], accepted["revision"])
        if pending["state"] != "review":
            raise Conflict("Review missing")
        return dict(
            available=True, peer=job["peer"], state=pending["state"], released=False
        )


def _text(value: object, maximum: int) -> str:
    if type(value) is not str or not value.strip() or len(value.encode()) > maximum:
        raise ValueError
    return value


def _application(root: Path, op: str, fields: _Row) -> _Row:
    if op == "workspace" and fields.keys() == {"question", "document"}:
        evidence, source, _ = execute(
            "red",
            "alice",
            _text(fields["question"], 512),
            [],
            _text(fields["document"], 4096),
            None,
            lambda _: None,
        )
        return dict(evidence=evidence, source=source)
    try:
        if op == "bot" and fields.keys() == {"question"}:
            result = sandbox(dict(op="bot", question=_text(fields["question"], 512)))
            if not result["available"]:
                raise Conflict("Offline bot unavailable")
            return dict(answer=result["answer"])
        if op == "network" and fields.keys() == {"topic"}:
            topic = fields["topic"]
            if topic not in ("access", "billing", "delivery"):
                raise ValueError
            network = _network(root, topic)
            return dict(topic=topic, state=network["state"], released=False)
        if op == "web" and fields.keys() == {"budgetCents", "maxDays"}:
            if not _bounded(fields["budgetCents"], 1_000_000) or not _bounded(
                fields["maxDays"], 365
            ):
                raise ValueError
            offers = [
                dict(cents=10000, days=5, approved=True),
                dict(cents=12500, days=2, approved=True),
                dict(cents=5000, days=1, approved=False),
            ]
            compare = importlib.import_module("delegation")._compare
            return dict(winner=compare(dict(fields, offers=offers), {}, "studio"))
    except ImportError as exc:
        raise Conflict("Offline application unavailable") from exc
    raise ValueError


class _ProjectDesigner(Studio):
    """Expose checkpoint metadata only on the project-scoped lab listener."""

    _checkpoints = True


class Lab:
    """One subject pair. Serialized revisions fence requests, including lost replies."""

    def __init__(
        self,
        root: Path,
        tenant: str,
        workspace: str,
        *,
        db: Database | None = None,
        ledger: Ledger | None = None,
    ):
        self.scope = (tenant, workspace)
        self.root = root
        self.agents = Intelligence(root / "agents")
        self.exercises = Exercises(root / "exercises", db=db)
        if ledger is not None and ledger.tenant != tenant:
            raise ValueError("Ledger scope mismatch")
        self._ledger = ledger
        self._active: _Row | None = None
        self._previous: _Row | None = None
        self._lock = Lock()
        self._fleet = Fleet()
        self._designer: Studio | None = None
        self._harness: HarnessWorkspace | None = None
        self._harness_gaps = 0
        self._revision = 0
        self._audit: deque[_Row] = deque(maxlen=32)
        self._controls: _Row = dict(
            features=dict.fromkeys(_FEATURES, True),
            pool=dict(east=2, west=2),
            schedule=dict(interval=30, jobs=5, paused=False, minute=0, next=30, runs=0),
        )
        self._count = 0
        self._quota = 32
        self._paused = False
        self._last: _Row | None = None

    def project_meter(self, limit: int | None, paused: bool | None) -> _Row:
        """Use the same budget and revision as the existing quota editor."""
        with self._lock:
            if limit is not None and (limit, paused) != (self._quota, self._paused):
                self._submit(
                    dict(
                        op="settings",
                        revision=self._revision,
                        fields=dict(limit=limit, paused=paused),
                    )
                )
            return dict(limit=self._quota, used=self._count, paused=self._paused)

    def request(self, tenant: str, workspace: str, role: str, body: _Row) -> _Row:
        if (tenant, workspace) != self.scope or role not in ("author", "reviewer"):
            raise PermissionError
        if type(body) is not dict or (body and role != "author"):
            raise PermissionError
        with self._lock:
            if body:
                self._submit(body)
            result = dict(
                tenant=tenant,
                workspace=workspace,
                role=role,
                lab=True,
                components=catalog(role, False, True),
                revision=self._revision,
                audit=list(self._audit),
                settings=dict(
                    limit=self._quota,
                    used=self._count,
                    paused=self._paused,
                    environment="Disposable · offline",
                    credentials="Synthetic bindings only",
                ),
            )
            if role == "author":
                result.update(
                    controls=self._controls,
                    intelligence=self.agents.snapshot(),
                    exercises=self.exercises.snapshot(),
                    result=self._last,
                    deployment=dict(active=self._active, previous=self._previous),
                )
            return deepcopy(result)

    def fleet_request(self, tenant: str, workspace: str, role: str, body: _Row) -> _Row:
        """Serialize both surfaces against the same work budget and feature policy."""
        if (tenant, workspace) != self.scope:
            raise PermissionError
        with self._lock:
            limits = dict(
                used=self._count,
                limit=self._quota,
                paused=self._paused,
                staging=self._controls["features"]["staging"],
            )
            result = self._fleet.request(role, body, limits)
            self._count += result.pop("_units")
            limits["used"] = self._count
            return dict(
                tenant=tenant,
                workspace=workspace,
                role=role,
                available=True,
                limits=limits,
                **result,
            )

    def graph_request(self, tenant: str, workspace: str, role: str, body: _Row) -> _Row:
        """Pin each history to the disposable project environment and its meter."""
        if (tenant, workspace) != self.scope or role not in ("author", "reviewer"):
            raise PermissionError
        if type(body) is not dict:
            raise ValueError
        body = body.copy()
        op = body.get("op")
        if role == "reviewer" and op not in (
            "list",
            "get",
            "diff",
            "run",
            "threads",
            "thread",
        ):
            raise PermissionError
        with self._lock:
            if self._designer is None and op not in ("thread", "threads"):
                self._designer = _ProjectDesigner(self.root / "graph-designer.sqlite")
            try:
                if op == "simulate":
                    if self._paused or self._count >= self._quota:
                        raise DesignerError(
                            "Work paused or budget exhausted. Check the project budget."
                        )
                    # Reserve before simulation, even if storing the report fails.
                    self._count += 1
                if type(op) is str and op in threads.COMMANDS:
                    result = threads.request(
                        self.root / "graph-threads.sqlite",
                        self._designer,
                        self._fleet,
                        role,
                        body,
                        not self._paused and self._count < self._quota,
                    )
                    self._count += result.pop("_units", 0)
                else:
                    assert self._designer is not None
                    result = self._designer.request(
                        "editor" if role == "author" else "auditor", body
                    )
            except DesignerError as error:
                if error.forbidden:
                    raise PermissionError from error
                result = dict(error=str(error))
            result["limits"] = dict(
                used=self._count, limit=self._quota, paused=self._paused
            )
            return result

    def _reserve_harness(self) -> None:
        # The lab lock covers quota validation, durable claim and dispatch.
        self._count += 1

    def harness_request(
        self, tenant: str, workspace: str, role: str, body: _Row
    ) -> _Row:
        """Only the unified lab attaches this method to its two authenticated ports."""
        if (tenant, workspace) != self.scope or role not in ("author", "reviewer"):
            raise PermissionError
        with self._lock:
            if self._harness is None:
                self._harness = HarnessWorkspace(self.root / "agent-harness.sqlite")
            started = time.monotonic()
            try:
                reply = self._harness.request(
                    role,
                    body,
                    allow_step=not self._paused and self._count < self._quota,
                    on_claim=self._reserve_harness,
                )
            except WorkspaceConflict as error:
                raise Conflict("Refresh the harness workspace") from error
            if reply.pop("_units") and self._ledger is not None:
                run = next(r for r in reply["runs"] if r["id"] == reply["selected"])
                checks = run["work"]["checks"]
                evaluated = run["status"] == "review" and checks
                score = 10000 if evaluated else None
                duration = round(1000 * (time.monotonic() - started))
                try:
                    self._ledger.append(
                        [
                            Event(
                                tenant,
                                "studio",
                                f"harness-{reply['revision']}",
                                run["id"],
                                int(time.time() * 1000),
                                "eval" if evaluated else "agent",
                                (
                                    "error"
                                    if run["status"] in ("failed", "held")
                                    else "ok"
                                ),
                                "procurement",
                                duration_ms=duration,
                                workflow="agent-harness",
                                score_bp=score,
                            )
                        ]
                    )
                except ValueError:
                    # A failed telemetry write cannot undo a committed turn.
                    self._harness_gaps += 1
            return dict(
                tenant=tenant,
                workspace=workspace,
                role=role,
                available=True,
                limits=dict(used=self._count, limit=self._quota, paused=self._paused),
                observationGaps=self._harness_gaps,
                **reply,
            )

    def _release(self, op: str) -> _Row:
        # A local slot stores a copy of the reviewed configuration. Do not
        # carry user documents or session memory into a deployment rehearsal.
        if op == "revert":
            if not self._active:
                raise ValueError
            self._active, self._previous = self._previous, None
            return {"active": self._active}
        candidate = self._active
        if op == "deploy":
            if (
                not self._last
                or self._last["op"] != "evaluate"
                or not self._last["data"]["passed"]
            ):
                raise ValueError("Evaluate this revision before staging")
            state = self.agents.snapshot()
            candidate = dict(
                revision=self._revision,
                config=state["config"],
                template=state["prompts"][state["active"] - 1],
            )
        if candidate is None:
            raise ValueError("No local deployment")
        with TemporaryDirectory(dir=self.root) as tmp:
            probe = Intelligence(Path(tmp))
            probe.apply("configure", candidate["config"])
            probe.apply("prompt", {"template": candidate["template"]})
            check = probe.apply("run", {"topic": "access"})
            if "access-guide#1" not in check["sources"]:
                raise ValueError("Smoke check failed")
        if op == "deploy":
            self._previous, self._active = self._active, candidate
        return dict(
            revision=candidate["revision"],
            verified=True,
            fixture="access-guide",
            tokens=check["tokens"],
            environment="Offline slot",
        )

    def _observe(self, op: str, value: _Row, duration: int) -> None:
        if self._ledger is None:
            return
        trace = self._revision if op == "evaluate" else self._revision + 1
        event = Event(
            self.scope[0],
            "studio",
            f"lab-{self._revision+1}",
            f"preview-{trace}",
            int(time.time() * 1000),
            "model" if op == "run" else "eval",
            "ok",
            "lab-agent",
            duration_ms=duration,
            workflow="studio-preview",
            model="fixture" if op == "run" else "",
            score_bp=None if op == "run" else int(value["score"] * 10000),
        )
        if op == "run":
            event = usage(
                event, value["inputUnits"], value["tokens"] - value["inputUnits"]
            )
        self._ledger.append([event])

    def _scheduling(self, op: str, fields: _Row) -> _Row:
        pool = self._controls["pool"]
        schedule = self._controls["schedule"]
        if op == "pool" and fields.keys() == {"east", "west"}:
            if not all(_bounded(v, 4) for v in fields.values()):
                raise ValueError
            pool.update(fields)
            return dict(pool)
        if op == "placement" and fields.keys() == {"slots", "outage"}:
            if not _bounded(fields["slots"], 4) or type(fields["outage"]) is not bool:
                raise ValueError
            return _placement(pool, fields["slots"], fields["outage"])
        if op == "schedule" and fields.keys() == {"interval", "jobs", "paused"}:
            if (
                not _bounded(fields["interval"], 1440)
                or not _bounded(fields["jobs"], 12)
                or type(fields["paused"]) is not bool
            ):
                raise ValueError
            schedule.update(fields, next=schedule["minute"] + fields["interval"])
            return dict(schedule)
        if op == "advance" and not fields:
            if schedule["paused"]:
                raise Conflict("Schedule paused")
            jobs, minute = schedule["jobs"], schedule["next"]
            result = _placement(pool, sum(pool.values()), False, jobs)
            schedule.update(
                minute=minute,
                next=minute + schedule["interval"],
                runs=schedule["runs"] + 1,
            )
            return dict(result, minute=minute, jobs=jobs)
        raise ValueError

    def _submit(self, body: _Row) -> None:
        if (
            body.keys() != {"op", "revision", "fields"}
            or type(body["revision"]) is not int
        ):
            raise ValueError
        op, fields = body["op"], body["fields"]
        if type(op) is not str or type(fields) is not dict:
            raise ValueError
        if body["revision"] != self._revision or self._revision >= _LIMIT:
            raise Conflict("Reload the workspace")
        if op in _WORK and (self._paused or self._count >= self._quota):
            raise Conflict("Work paused or budget exhausted")
        features = self._controls["features"]
        for name, commands in _FEATURES.items():
            if op in commands and not features[name]:
                raise Conflict("Feature disabled")
        start = time.monotonic()
        if op in _AGENT:
            value = self.agents.apply(op, fields)
            if op not in ("search", "recall", "run"):
                value = {"saved": True}
        elif op in _EXERCISES:
            value = self.exercises.apply(op, fields)
            if op == "connectors":
                value["channels"] = [
                    row["operation"]
                    for row in connector_inventory()
                    if row["family"] == "messaging"
                ]
        elif op == "feature":
            if (
                fields.keys() != {"name", "enabled"}
                or type(fields["name"]) is not str
                or fields["name"] not in features
                or type(fields["enabled"]) is not bool
            ):
                raise ValueError
            features[fields["name"]] = fields["enabled"]
            value = dict(fields)
        elif op in _FEATURES["scheduling"]:
            value = self._scheduling(op, fields)
        elif op in _APPS:
            value = _application(self.root, op, fields)
        elif op == "settings":
            if (
                fields.keys() != {"limit", "paused"}
                or type(fields["limit"]) is not int
                or not max(1, self._count) <= fields["limit"] <= 128
                or type(fields["paused"]) is not bool
            ):
                raise ValueError
            self._quota, self._paused = fields["limit"], fields["paused"]
            value = dict(limit=self._quota, paused=self._paused)
        elif fields:
            raise ValueError
        elif op in ("deploy", "smoke", "revert"):
            value = self._release(op)
        elif op == "protocol":
            value = _protocol()
        elif op == "applications":
            value = _applications(self.root)
        elif op == "evaluate":
            if not self._last or self._last["op"] != "run":
                raise ValueError
            response = self._last["data"]
            citations = response["sources"]
            actual = (
                "cited"
                if citations and all(s in response["output"] for s in citations)
                else "uncited"
            )
            value = sandbox(
                dict(
                    op="evaluate",
                    expected="cited",
                    observed=actual,
                    tools="lookup",
                    actual="lookup" if "lookup" in response["trace"] else "none",
                )
            )
            value.update(tokens=response["tokens"], runRevision=self._revision)
        else:
            raise ValueError
        if op in ("run", "evaluate"):
            self._observe(op, value, round(1000 * (time.monotonic() - start)))
        self._count += int(op in _WORK)
        self._revision += 1
        self._last = dict(op=op, data=value)
        self._audit.appendleft(
            dict(
                revision=self._revision,
                op=op,
                durationMs=round(1000 * (time.monotonic() - start)),
                actor="author",
            )
        )
