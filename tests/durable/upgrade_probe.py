"""Private child process for qualify_upgrade.sh. Run the shell driver only."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import maple
from maple.autonomy.workflow import Workflow, WorkflowContext
from maple.durable._graph import compile_graph, pure_node
from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError

WS = "upgrade"
RECEIPT = Path("receipt.json")
HISTORY = Path("guarded.json")


def legacy(owner: Database, seed: bool) -> None:
    graph = Workflow("legacy")
    graph.add_node("read", pure_node).unwrap()
    graph.set_entry_point("read").unwrap()
    plan = compile_graph(graph, "v1")
    client = DurableClient(replace(owner, user="old_client"), WS)
    if seed:
        owner.install()
        with owner._transaction() as cur:
            cur.execute("SELECT to_regclass('maple_v1.guard_runs')")
            assert cur.fetchone()[0] is None
            cur.execute("CREATE ROLE old_client LOGIN")
            cur.execute("CREATE ROLE old_worker LOGIN")
            cur.execute("CREATE ROLE new_worker LOGIN")
            cur.execute("CREATE ROLE reviewer LOGIN")
        owner.grant(client.db.user, WS, "submitter")
        owner.grant("old_worker", WS, "worker", "legacy@v1")
        plan.define(owner, WS)
    receipt = plan.submit(client, "request", 2)
    if seed:
        RECEIPT.write_text(json.dumps(receipt))
        print("Baseline queued legacy work without guarded tables")
        return
    assert receipt == json.loads(RECEIPT.read_text())
    worker = replace(owner, user="old_worker")
    with plan.worker(worker, WS, "original", {"read": lambda p, prev, key: p + 1}) as w:
        assert w.run_once()
        assert not w.run_once()
    assert client.result(receipt["run_id"]) == {"read": 3}
    print("Previous client recovered identical receipt and completed pending work")


def guarded(owner: Database, upgrade: bool) -> None:
    from test_guard_processes import _plan

    from maple.durable._guarded import GuardedPlan
    from maple.durable.registry import Registry

    plan: GuardedPlan = _plan(WS)
    client = replace(owner, user="old_client")
    if upgrade:
        owner.install()
        owner.install()
        plan.define(owner)
        owner.grant(client.user, WS, "submitter")
        owner.grant("reviewer", WS, "approver")
        owner.grant("new_worker", WS, "worker", plan.cap)
        owner.grant(owner.user, WS, "operator")
        worker = replace(owner, user="new_worker")
        reviewer = replace(owner, user="reviewer")
        registry = Registry(worker, WS)
        token = registry.register("new", [plan.cap])
        calls = []

        def pay(ctx: WorkflowContext) -> dict[str, str]:
            calls.append(ctx.state["amount"])
            return {"receipt": "synthetic"}

        def advance() -> str:
            return plan.step(worker, "invoice", "new", token, {"pay": pay})

        plan.submit(client, "invoice", {"amount": 10000})
        assert advance() == "awaiting_approval" and not calls
        pending = plan.status(reviewer, "invoice")
        plan.approve(reviewer, "invoice", pending["request_id"], ttl=60)
        assert advance() == "completed" and calls == [10000]
        registry.withdraw("new", token)
        plan.revoke(owner)
        HISTORY.write_text(json.dumps(plan.status(client, "invoice")))
        print("Repeated install, paused, approved, dispatched once and retired plan")
    else:
        assert plan.status(client, "invoice") == json.loads(HISTORY.read_text())
        try:
            plan.submit(client, "other", {"amount": 10000})
        except DurableError as exc:
            assert exc.code == "POLICY_REVOKED"
        else:
            raise AssertionError("Retired plan accepted work")
        print("Guarded status unchanged after rollback and new admission refused")


if __name__ == "__main__":
    lab = Path.cwd()
    stage = sys.argv[1]
    legacy_stage = stage in ("seed", "rollback")
    source = lab / "base" if legacy_stage else Path(__file__).resolve().parents[2]
    if (
        not __debug__
        or not lab.name.startswith("maple-upgrade.")
        or lab.parent != Path("/tmp").resolve()
        or Path(maple.__file__).resolve().parent != source / "maple"
        or Path(os.environ["MAPLE_PG_SOCKET"]).resolve()
        != lab / "socket/.s.PGSQL.28681"
        or os.getenv("MAPLE_PG_HOST")
    ):
        raise SystemExit("Use qualify_upgrade.sh with assertions enabled")
    db = Database.from_env()
    if legacy_stage:
        legacy(db, stage == "seed")
    elif stage in ("upgrade", "inspect"):
        guarded(db, stage == "upgrade")
    else:
        raise SystemExit("Unknown stage")
