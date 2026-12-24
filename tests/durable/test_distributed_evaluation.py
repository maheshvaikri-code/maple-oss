"""Qualification of the private distributed evaluation adapter."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock
from uuid import uuid4

import pytest

from maple.autonomy.evaluation import EvalResult
from maple.durable import Database, DurableClient, DurableError, DurableWorker
from maple.durable._evaluation import evaluation_handler, evaluation_plan, schedule
from maple.monitoring.distributed import EvaluationLedger


@pytest.mark.parametrize(
    "cases", [(), ("ok", ""), ("ok", "ok"), ("../bad",), tuple(map(str, range(257)))]
)
def test_invalid_manifest_never_submitted(cases: tuple[str, ...]) -> None:
    client = Mock(spec=DurableClient)
    with pytest.raises(ValueError):
        schedule(client, "demo", "1", cases)
    client.submit.assert_not_called()


def test_worker_only_invokes_local_cases() -> None:
    with pytest.raises(ValueError, match="local"):
        evaluation_handler({})
    run = Mock(return_value=EvalResult("wrong", True, 1.0))
    handler = evaluation_handler({"one": run})
    payload = dict(producer="a" * 64, sequence=1, case_id="one")
    for changes in (
        {"handler": "other"},
        {"case_id": "unknown"},
        {"sequence": True},
        {"producer": ""},
    ):
        with pytest.raises(ValueError):
            handler({**payload, **changes}, {}, "key")
    run.assert_not_called()
    with pytest.raises(ValueError, match="case"):
        handler(payload, {}, "key")
    run.return_value = EvalResult("one", True, 1.0, actual_output="private")
    assert handler(payload, {}, "key") == {**payload, "passed": True}


@pytest.mark.parametrize(
    "changes",
    [
        {"producer": "b" * 64},
        {"case_id": "one"},
        {"sequence": 1},
        {"sequence": 2.0},
        {"passed": 1},
        {"extra": "value"},
    ],
)
def test_malformed_last_outcome_leaves_ledger_empty(
    tmp_path: Path, changes: dict[str, object]
) -> None:
    client = Mock(workspace="lab")
    client.db.user = "client"
    client.submit.side_effect = [{"run_id": "a"}, {"run_id": "b"}]
    batch = schedule(client, "demo", "1", ("one", "two"))
    ledger = EvaluationLedger(tmp_path / "counts", (batch.producer,))
    client.result.side_effect = [
        {"evaluate": {**call.args[3], "passed": True, **(changes if i else {})}}
        for i, call in enumerate(client.submit.call_args_list)
    ]
    with pytest.raises(ValueError):
        batch.collect(ledger)
    assert ledger.cursor(batch.producer) == 0


@pytest.mark.durable
def test_parallel_recovery_and_ledger_replay(
    durable_db: Database, tmp_path: Path
) -> None:
    ws = "evaluation-" + uuid4().hex
    durable_db.define(ws, "evaluation", "1", evaluation_plan())
    durable_db.grant("maple_test_client", ws, "submitter")
    durable_db.grant("maple_test_worker", ws, "worker", "evaluation@1")
    client = DurableClient(replace(durable_db, user="maple_test_client"), ws)
    db = replace(durable_db, user="maple_test_worker")
    cases = ("one", "two", "three")
    with durable_db._transaction() as cur:
        cur.execute("INSERT INTO maple_v1.capacity VALUES(%s,1)", (ws,))
    with pytest.raises(DurableError, match="OVERLOADED"):
        schedule(client, "demo", "1", cases)
    with durable_db._transaction() as cur:
        cur.execute("SELECT run_id FROM maple_v1.runs WHERE workspace=%s", (ws,))
        ((first,),) = cur.fetchall()
        cur.execute(
            "UPDATE maple_v1.capacity SET max_active=3 WHERE workspace=%s", (ws,)
        )
    with pytest.raises(DurableError, match="IDEMPOTENCY_CONFLICT"):
        schedule(client, "demo", "1", cases[:2])
    batch = schedule(client, "demo", "1", cases)
    assert batch.run_ids[0] == first
    path = tmp_path / "counts"
    ledger = EvaluationLedger(path, (batch.producer,))
    barrier = Barrier(2, timeout=5)

    def evaluate(name: str, parallel: bool) -> EvalResult:
        if parallel:
            barrier.wait()
        return EvalResult(name, name != "two", float(name != "two"))

    handlers = {
        "evaluate": evaluation_handler(
            {name: partial(evaluate, name, True) for name in cases}
        )
    }
    with DurableWorker(db, ws, "A", "evaluation", "1", handlers) as a, DurableWorker(
        db, ws, "B", "evaluation", "1", handlers
    ) as b, ThreadPoolExecutor(2) as pool:
        tasks = [pool.submit(worker.run_once) for worker in (a, b)]
        assert all(task.result(timeout=10) for task in tasks)
    with pytest.raises(DurableError, match="RESULT_NOT_READY"):
        batch.collect(ledger)
    assert ledger.cursor(batch.producer) == 0
    resumed = schedule(DurableClient(client.db, ws), "demo", "1", cases)
    assert resumed == batch
    handlers = {
        "evaluate": evaluation_handler(
            {name: partial(evaluate, name, False) for name in cases}
        )
    }
    with DurableWorker(db, ws, "C", "evaluation", "1", handlers) as replacement:
        assert replacement.run_once()
        assert not replacement.run_once()
    assert ledger.record(batch.producer, {"sequence": 1, "passed": True})
    restarted = EvaluationLedger(path, (batch.producer,))
    assert resumed.collect(restarted) == 2
    assert resumed.collect(restarted) == 0
    assert restarted.summary() == {"total": 3, "passed": 2, "failed": 1}
    conflicting = EvaluationLedger(tmp_path / "other", (batch.producer,))
    assert conflicting.record(batch.producer, {"sequence": 1, "passed": False})
    with pytest.raises(ValueError, match="conflicting replay"):
        resumed.collect(conflicting)
    assert conflicting.cursor(batch.producer) == 1
