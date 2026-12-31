"""Private Web Network simulation. No model, MCP or partner network traffic."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from network_relay import Relay

from maple.agent_harness import AgentHarness
from maple.agent_harness._lab import ARTICLES, GRANTS, _Offline, specialist
from maple.autonomy.agent import AutonomousAgent
from maple.autonomy.evaluation import EvalResult
from maple.connect import Gateway
from maple.connect.mcp import discover
from maple.core.result import Result
from maple.llm.types import ChatMessage, LLMResponse, TokenUsage
from maple.observe import Event, eval_event

_Record = dict[str, Any]
_TEAMS = {1: ("research", "review"), 2: ("research", "review", "verify")}
_REVIEWERS = {"red": "robin", "blue": "jules"}


class _Handbook:
    """An in-process MCP tool fixture. Only synthetic topics are meaningful."""

    def list_tools(self) -> list[_Record]:
        return [
            dict(
                name="lookup",
                inputSchema={
                    "type": "object",
                    "properties": {"topic": {"type": "string"}},
                    "required": ["topic"],
                    "additionalProperties": False,
                },
            )
        ]

    def call_tool(self, name: str, arguments: dict[str, str]) -> _Record:
        if name != "lookup" or arguments.keys() != {"topic"}:
            raise ValueError
        guide = ARTICLES["Review " + arguments["topic"]]
        return {"content": [{"type": "text", "text": guide}]}


def _expected(goal: str) -> list[str]:
    article = ARTICLES[goal]
    words = len(article.split())
    return [
        article,
        f"Policy verified ({words} words). Request independent sign-off.",
        f"Both records match the {goal.split()[1]} handbook. No action was sent.",
    ]


def _verify(goal: str, memory: str) -> str:
    # Independently recompute the word count from the canonical article.
    if memory != "\n".join(_expected(goal)[:2]):
        raise ValueError("unexpected handoff")
    return "Cross-check both records."


class _DeskModel(_Offline):
    def complete(
        self,
        messages: list[ChatMessage],
        tools: Any = None,
        temperature: Any = None,
        max_tokens: Any = None,
        stop: Any = None,
    ) -> Result[LLMResponse, dict[str, Any]]:
        prompt = messages[-1].content
        if (
            isinstance(prompt, str)
            and prompt.endswith("\nCross-check both records.")
            and not tools
        ):
            goal = prompt.split("\n")[0]
            return Result.ok(
                LLMResponse(
                    content=_expected(goal)[2],
                    usage=TokenUsage(24, 12, 36),
                    finish_reason="stop",
                )
            )
        return super().complete(messages, tools, temperature, max_tokens, stop)


def _specialist() -> AutonomousAgent:
    agent = specialist()
    agent.llm = _DeskModel(agent.autonomy_config.llm)
    return agent


def _team(root: Path, version: int) -> AgentHarness:
    return AgentHarness(
        root / f"team-{version}.sqlite",
        version=f"mesh-{version}",
        grants=GRANTS,
        routes=(("offline", _specialist),),
        team=_TEAMS[version],
        budget=384,
        skills={
            "research": lambda *_: "Retrieve the policy.",
            "review": lambda *_: "Verify the policy.",
            "verify": _verify,
        },
        hooks=(lambda stage, name, text: stage != "input" or text in ARTICLES,),
    )


class Host:
    """The relay owns dispatch. Each harness independently seals its results."""

    def __init__(self, root: Path):
        self.relay = Relay(root / "relay.sqlite")
        self._teams = {version: _team(root, version) for version in _TEAMS}
        with self.relay._transaction("system") as db:
            db.execute("""CREATE TABLE IF NOT EXISTS links(
                tenant TEXT NOT NULL, job TEXT NOT NULL, run TEXT NOT NULL,
                PRIMARY KEY(tenant,job), UNIQUE(tenant,run))""")
            db.execute("""CREATE TABLE IF NOT EXISTS lookups(
                tenant TEXT NOT NULL, job TEXT NOT NULL, actor TEXT NOT NULL,
                operation TEXT NOT NULL, event TEXT NOT NULL, request TEXT NOT NULL,
                PRIMARY KEY(tenant,job,event))""")

    def _lookup(self, tenant: str, job: _Record) -> None:
        # Only an accepted topic-specific offer can reach this committed claim.
        grant = (tenant, job["peer"], "handbook.lookup")
        arguments = {"topic": job["topic"]}

        def audit(org: str, actor: str, name: str, event: str, request: str) -> None:
            with self.relay._transaction(tenant) as db:
                db.execute(
                    "INSERT INTO lookups VALUES (?,?,?,?,?,?)",
                    (org, job["id"], actor, name, event, request),
                )

        gateway = Gateway(
            discover("handbook", _Handbook(), {"lookup": "Read synthetic policy"}),
            [grant],
            audit=audit,
            approve=lambda org, actor, name, args: (
                job["state"] == "running"
                and (org, actor, name) == grant
                and args == arguments
            ),
        )
        result = gateway.call(*grant, arguments)
        expected = ARTICLES["Review " + job["topic"]]
        if result != {"content": [{"type": "text", "text": expected}]}:
            raise RuntimeError("invalid policy evidence")

    def _run(self, tenant: str, job: _Record) -> str:
        self._lookup(tenant, job)
        host = self._teams[job["release"]]
        actor = job["actor"]
        run = host.submit(actor, "Review " + job["topic"], job["id"])
        with self.relay._transaction(tenant) as db:
            db.execute(
                "INSERT INTO links VALUES (?,?,?)", (tenant, job["id"], run["id"])
            )
        for _ in _TEAMS[job["release"]]:
            if run["status"] != "queued":
                break
            run = host.step(actor, run["id"], run["revision"])
        return "review" if run["status"] == "review" else "held"

    def tick(self, tenant: str, uid: str, revision: int) -> _Record:
        return self.relay.tick(
            tenant, uid, revision, lambda job: self._run(tenant, job)
        )

    def _links(self, tenant: str) -> dict[str, str]:
        with self.relay._transaction(tenant, readonly=True) as db:
            return dict(
                db.execute("SELECT job,run FROM links WHERE tenant=?", (tenant,))
            )

    def decide(
        self, tenant: str, actor: str, uid: str, revision: int, approved: bool
    ) -> _Record:
        if actor != _REVIEWERS[tenant]:
            raise PermissionError

        def apply(job: _Record) -> None:
            host = self._teams[job["release"]]
            run = self._links(tenant)[uid]
            host.decide(actor, run, 2 * len(_TEAMS[job["release"]]), approved)

        return self.relay.decide(tenant, uid, revision, approved, apply)

    def snapshot(self, tenant: str, actor: str, *, export: bool = False) -> _Record:
        data = self.relay.snapshot(tenant)
        links = self._links(tenant)
        metrics = dict(completed=0, failed=0, passed=0, tokens=0)
        events = []
        for job in data["jobs"]:
            job["frames"] = []
            uid, state, release = job["id"], job["state"], job["release"]
            if state not in ("review", "completed", "denied", "held"):
                continue
            run = None
            if uid in links:
                run = self._teams[release].replay(_REVIEWERS[tenant], links[uid])
                metrics["tokens"] += run["spent"]
                if state == run["status"] and (
                    state == "completed"
                    or (state == "review" and actor == _REVIEWERS[tenant])
                ):
                    job["frames"] = run["frames"]
            if state == "review":
                continue
            ok = state == "completed"
            metrics["completed" if ok else "failed"] += 1
            passed = bool(
                run
                and ok
                and run["status"] == state
                and [frame["text"] for frame in run["frames"]]
                == _expected("Review " + job["topic"])[: len(_TEAMS[release])]
            )
            metrics["passed"] += int(passed)
            if export:
                meta = dict(
                    tenant=tenant,
                    producer="mesh",
                    trace_id=uid,
                    timestamp_ms=job["updated_ms"],
                    agent=f"team-{release}",
                )
                events.append(
                    Event(
                        **meta,
                        event_id=uid + ".workflow",
                        kind="workflow",
                        workflow="desk",
                        status="ok" if ok else "error",
                    ).to_dict()
                )
                events.append(
                    eval_event(
                        EvalResult("desk", passed, float(passed)),
                        **meta,
                        event_id=uid + ".eval",
                    ).to_dict()
                )
        return {"events": events} if export else dict(data, metrics=metrics)
