"""Seed a fixed campaign before serving the disposable lab. Never accept browser jobs."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any

from maple.autonomy.evaluation import EvalCase, EvalResult, EvaluationHarness
from maple.durable import Database, DurableClient, DurableWorker
from maple.durable._evaluation import evaluation_handler, evaluation_plan, schedule
from maple.monitoring.distributed import EvaluationLedger


@dataclass(frozen=True)
class _Campaign:
    tenant: str
    workspace: str
    cases: tuple[tuple[str, str, str, bool], ...]
    replayed: int

    def report(self, tenant: str, workspace: str) -> dict[str, Any]:
        if (tenant, workspace) != (self.tenant, self.workspace):
            raise ValueError("Campaign scope mismatch")
        passed = sum(case[-1] for case in self.cases)
        return dict(
            passed=passed,
            failed=len(self.cases) - passed,
            replayed=self.replayed,
            cases=[
                dict(id=run, name=name, worker=agent, passed=ok)
                for run, name, agent, ok in self.cases
            ],
        )


def _check(name: str, amount: int, expected: str) -> EvalResult:
    case = EvalCase(name, amount, expected)
    return (
        EvaluationHarness(max_cases=1)
        .run([case], lambda value: "review" if value >= 500 else "accept")
        .unwrap()
        .results[0]
    )


def seed_campaign(
    owner: Database, tenant: str, workspace: str, directory: Path
) -> _Campaign:
    """Exercise two worker registrations, a known mismatch and ledger replay."""
    owner.define(workspace, "evaluation", "1", evaluation_plan())
    owner.grant("runner", workspace, "worker", "evaluation@1")
    client = DurableClient(replace(owner, user="sender"), workspace)
    checks = {
        "small-order": partial(_check, "small-order", 42, "accept"),
        "large-order": partial(_check, "large-order", 850, "review"),
        "threshold": partial(_check, "threshold", 500, "review"),
        "intentional-mismatch": partial(_check, "intentional-mismatch", 501, "accept"),
    }
    batch = schedule(client, "routing-check", "1", tuple(checks))
    worker = replace(owner, user="runner")
    handlers = {"evaluate": evaluation_handler(checks)}
    with DurableWorker(
        worker, workspace, "Eval-East", "evaluation", "1", handlers
    ) as a, DurableWorker(
        worker, workspace, "Eval-West", "evaluation", "1", handlers
    ) as b, ThreadPoolExecutor(
        max_workers=2
    ) as pool:
        for _ in range(2):
            _wave(pool, a, b)
    path = directory / "campaign.sqlite"
    ledger = EvaluationLedger(path, (batch.producer,))
    if batch.collect(ledger) != len(checks):
        raise RuntimeError("Incomplete campaign")
    reopened = EvaluationLedger(path, (batch.producer,))
    replayed = batch.collect(reopened)
    rows = tuple(
        (
            run,
            name,
            client.status(run)["tasks"][0]["agent_id"],
            client.result(run)["evaluate"]["passed"],
        )
        for run, name in zip(batch.run_ids, batch.case_ids)
    )
    if (
        replayed
        or reopened.summary() != {"total": 4, "passed": 3, "failed": 1}
        or {case[2] for case in rows} != {"Eval-East", "Eval-West"}
    ):
        raise RuntimeError("Unexpected campaign evidence")
    return _Campaign(tenant, workspace, rows, replayed)


def _wave(pool: ThreadPoolExecutor, a: DurableWorker, b: DurableWorker) -> None:
    futures = [pool.submit(instance.run_once) for instance in (a, b)]
    # claim_task can return idle on a concurrent change to the candidate.
    # Wait for both claims to settle, then poll each idle worker once.
    # Never repeat a reported attempt, exception or ambiguous finish.
    attempted = [future.result(timeout=15) for future in futures]
    for instance, reported in zip((a, b), attempted):
        if not reported and not pool.submit(instance.run_once).result(timeout=15):
            raise RuntimeError("Missing campaign case")
