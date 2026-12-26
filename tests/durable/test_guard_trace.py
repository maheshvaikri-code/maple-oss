"""Correlate two workers, one guarded synthetic operation and one model charge."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import Guardrails, StagePolicy
from maple.connect.contract import Operation
from maple.connect.gateway import Gateway
from maple.connect.guardrails import graph_node
from maple.durable._guarded import GuardedPlan
from maple.durable.registry import Registry
from maple.observe.contract import RateCard
from maple.observe.guardrails import GuardTrace
from maple.observe.ledger import Ledger


@pytest.mark.durable
@pytest.mark.skipif(os.name != "posix", reason="Observe requires private POSIX storage")
@pytest.mark.parametrize("reject", [False, True])
def test_correlated_trace(durable_db, tmp_path, reject):
    ws = "trace-" + uuid4().hex
    client = replace(durable_db, user="maple_test_client")
    approver = replace(durable_db, user="maple_test_approver")
    worker = replace(durable_db, user="maple_test_worker")
    graph = GraphDefinition(
        json.dumps(
            {
                "version": 1,
                "name": "invoice",
                "entry": "submit",
                "inputs": ["reference"],
                "state": {"reference": "string", "receipt": "string"},
                "required_stages": ["node.enter"],
                "nodes": {"submit": {"writes": ["receipt"], "next": "__end__"}},
            }
        )
    )

    def policy(stage, effect, when=None):
        rule = {"id": "PrivateRule", "stage": stage, "effect": effect}
        if stage == "node.enter":
            rule["target"] = "submit"
        if when:
            rule["when"] = when
        return StagePolicy(
            json.dumps(
                {
                    "schema": 1,
                    "tenant": ws,
                    "revision": "PrivateRevision",
                    "stages": [stage],
                    "rules": [rule],
                }
            )
        )

    plan = GuardedPlan(
        graph, policy("node.enter", "require_approval"), "1", effects=["submit"]
    )
    plan.define(durable_db)
    for principal, role in [(client, "submitter"), (approver, "approver")]:
        durable_db.grant(principal.user, ws, role)
    durable_db.grant(worker.user, ws, "worker", plan.cap)
    rid = "PrivateRun"
    plan.submit(client, rid, {"reference": "PrivatePrompt"})
    tmp_path.chmod(0o700)
    path = tmp_path / "ledger.db"
    calls = []
    sinks = []
    for producer in ("workerA", "workerB"):
        sink = GuardTrace(
            Ledger(path, ws), producer=producer, trace_id="traceA", agent="agentA"
        )
        sinks.append(sink)
        operation = Operation(
            "invoice.issue",
            "Synthetic test",
            ("reference",),
            lambda args, secret: calls.append(args) or "PrivateReceipt",
            credential="alias",
        )
        gateway = Gateway(
            [operation],
            [(ws, "actor", operation.name)],
            audit=lambda *args: None,
            approve=lambda *args: True,
            resolve=lambda *args: "PrivateCredential",
            guardrails=Guardrails(
                ws,
                policy(
                    "tool.before",
                    "deny",
                    {
                        "key": "reference",
                        "op": "eq",
                        "value": "PrivatePrompt" if reject else "other",
                    },
                ),
                observe=sink,
            ),
        )
        node = graph_node(
            gateway,
            tenant=ws,
            actor="actor",
            name=operation.name,
            fields=("reference",),
            output="receipt",
        )
        token = Registry(worker, ws).register(producer, [plan.cap])
        state = plan.step(worker, rid, producer, token, {"submit": node}, observe=sink)
        status = plan.status(client, rid)
        assert sink.durable(status) > 0
        if producer == "workerA":
            assert state == "awaiting_approval"
            assert not calls
            plan.approve(approver, rid, status["request_id"])
        else:
            assert state == ("needs_reconciliation" if reject else "completed")
    assert len(calls) == int(not reject)
    assert sinks[0].durable(status) == 0
    cost = dict(
        event_id="charge1",
        timestamp_ms=1720000000123,
        model="modelA",
        prompt_tokens=10,
        completion_tokens=4,
        rates=RateCard("demo", 2, 5, 1, 1),
    )
    assert sinks[1].model(**cost) == 1
    assert sinks[1].model(**cost) == 0
    report = sinks[0].summary()
    assert report["cost_nusd"] == 40
    assert report["decisions"]["require_approval"] == 2
    assert report["decisions"].get("deny", 0) == int(reject)
    assert report["transitions"]["consume"] == 1
    rendered = json.dumps(
        [event.to_dict() for event in Ledger(path, ws).read()] + [report]
    )
    for forbidden in ("Private", approver.user, worker.user, client.user, token):
        assert forbidden not in rendered
