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
from maple.connect import connector_inventory
from maple.discovery.registry import AgentRegistry
from maple.durable import Database
from maple.observe import Event, Ledger, usage
from tools._studio_catalog import catalog
from tools._studio_directory import Conflict
from tools._studio_exercises import Exercises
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
_WORK = {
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


def _placement(fields: _Row) -> _Row:
    if fields.keys() != {"slots", "outage"} or type(fields["outage"]) is not bool:
        raise ValueError
    limit = fields["slots"]
    if type(limit) is not int or not 1 <= limit <= 4:
        raise ValueError
    hosts = {k: dict(tenant="lab", skill="square", slots=2) for k in ("east", "west")}
    policy = dict(hosts=hosts, quotas={"lab": limit}, attempts=2)
    jobs = [
        dict(id=f"job{i}", tenant="lab", skill="square", value=i) for i in range(1, 6)
    ]
    state = advance(initial(policy, jobs), list(hosts), {})
    waves = []
    for _ in range(8):
        active = {j["id"]: j["host"] for j in state["jobs"] if j["status"] == "running"}
        if not active:
            break
        waves.append(active)
        failed = fields["outage"] and len(waves) == 1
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
    web: _Row = {"available": False}
    if importlib.util.find_spec("mesh_host"):
        with TemporaryDirectory(dir=root) as tmp:
            host = importlib.import_module("mesh_host").Host(Path(tmp))
            host.relay.register("red", "pat", "access", "partner.test")
            job = host.relay.submit("red", "alice", str(uuid4()), "access")
            accepted = host.relay.accept("red", "pat", job["id"], 0, "access")
            pending = host.tick("red", job["id"], accepted["revision"])
            if pending["state"] != "review":
                raise RuntimeError("Review missing")
            web = dict(
                available=True, peer=job["peer"], state=pending["state"], released=False
            )
    return dict(
        bot=bot,
        workspace=dict(evidence=text, source=source, stages=stages),
        network=web,
    )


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
        self._revision = 0
        self._audit: deque[_Row] = deque(maxlen=32)
        self._count = 0
        self._quota = 32
        self._paused = False
        self._last: _Row | None = None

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
                    intelligence=self.agents.snapshot(),
                    exercises=self.exercises.snapshot(),
                    result=self._last,
                    deployment=dict(active=self._active, previous=self._previous),
                )
            return deepcopy(result)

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
        elif op == "placement":
            value = _placement(fields)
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
