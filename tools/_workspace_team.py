"""Private server-bound identities and content-free team reports (ADR 261)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from maple.durable import Database, DurableError
from maple.observe import Event, summarize
from tools._workspace_pg import TeamStore, _role
from tools._workspace_state import Conflict

TENANTS = ("red", "blue")
MEMBERS = ("alice", "bob", "robin")


def summary(tenant: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Only turns carry a measured latency. Never price missing usage at zero."""
    observations = []
    estimates = []
    for row in rows:
        model = row["model"]
        turn = row["action"] == "turn"
        observations.append(
            Event(
                tenant,
                "workspace",
                str(row["seq"]),
                row["trace"],
                row["at"],
                "model" if model else "retrieval" if turn else "workflow",
                "ok",
                "support",
                duration_ms=row["latencyMs"] if turn else None,
                model=row.get("modelId", "unidentified") if model else "",
                prompt_tokens=row["promptTokens"],
                completion_tokens=row["completionTokens"],
            )
        )
        if model:
            estimates.append(row["costNusd"])
    totals = summarize(observations)
    cost = sum(estimates) if estimates and None not in estimates else None
    return dict(
        count=totals["count"],
        p95Ms=totals["p95_ms"],
        promptTokens=totals["prompt_tokens"],
        completionTokens=totals["completion_tokens"],
        costNusd=cost if cost is not None and cost < 2**53 else None,
    )


@dataclass(frozen=True)
class Reader:
    role = "reader"
    store: TeamStore
    tenant: str

    def snapshot(self) -> dict[str, Any]:
        rows = self.store.report(self.tenant)
        return dict(tenant=self.tenant, events=rows, summary=summary(self.tenant, rows))


@dataclass(frozen=True)
class Team:
    store: TeamStore
    model: str | None
    rates: tuple[int, int] | None

    @classmethod
    def open(
        cls, initialize: bool, qwen: str | None, rates: tuple[int, int] | None
    ) -> Team:
        db = Database.from_env()
        if db.database != "maple_workspace_lab" or db.host or not db.unix_sock:
            raise DurableError("PRIVATE_LAB_REQUIRED")
        store = TeamStore(db)
        if initialize:
            store.install()
        for tenant in TENANTS:
            store.state(tenant, "author")
            store.report(tenant)
        return cls(store, qwen, rates)

    def read(
        self, tenant: str, actor: str, decision: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        state = (
            self.store.state(tenant, _role(actor))
            if decision is None
            else self.store.decide(tenant, actor, decision)
        )
        return dict(state, tenant=tenant, actor=actor)

    def turn(
        self,
        tenant: str,
        actor: str,
        thread: str,
        run: str,
        question: str,
        parent: str | None,
    ) -> tuple[dict[str, Any], bool]:
        if _role(actor) != "author":
            raise PermissionError
        previous = self.store.replay(tenant, thread, run, question, parent)
        if previous is not None:
            return previous, False
        history = []
        if parent is not None:
            items = self.store.state(tenant, "author")["items"]
            current = next((item for item in items if item["threadId"] == thread), None)
            if (
                not current
                or current["runId"] != parent
                or current["status"] not in ("draft", "miss")
            ):
                raise Conflict("parent changed")
            history = [
                *current.get("history", []),
                {k: current[k] for k in ("runId", "question", "draft", "source")},
            ]
        from tools._workspace_answer import respond

        draft, source, stats = respond(
            tenant, actor, question, history, model=self.model, rates=self.rates
        )
        if stats["model"]:
            stats["modelId"] = self.model
        return (
            self.store.create(
                tenant, actor, thread, run, question, draft, source, parent, stats
            ),
            True,
        )
