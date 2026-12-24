# Distributed evaluation preview

This private adapter schedules 1–256 synthetic cases on regular durable
workers. Each case produces a single pass flag. Evaluators, fixtures,
observations and judge output stay on the worker. Use non-sensitive IDs
because PostgreSQL stores case IDs and request keys.

## Try it in an isolated workspace

Use a freshly installed test authority configured through `MAPLE_PG_*`.
This example runs both roles locally with the deployment owner for
convenience. In separate processes the owner installs the definition and
grants once. Give the controller only `submitter` and each worker only
`worker` for `evaluation@1`. Each worker needs a distinct registration ID
and the same local roster of pure, bounded, deterministic callbacks.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.autonomy.evaluation import EvalResult
from maple.durable import Database, DurableClient, DurableWorker
from maple.durable._evaluation import evaluation_handler, evaluation_plan, schedule
from maple.monitoring.distributed import EvaluationLedger

db = Database.from_env()
ws = "evaluation-demo"
db.define(ws, "evaluation", "1", evaluation_plan())
db.grant(db.user, ws, "submitter")
db.grant(db.user, ws, "worker", "evaluation@1")

client = DurableClient(db, ws)
batch = schedule(client, "smoke", "1", ("a", "b"))
cases = {
    "a": lambda: EvalResult("a", True, 1.0),
    "b": lambda: EvalResult("b", False, 0.0),
}
handlers = {"evaluate": evaluation_handler(cases)}
with DurableWorker(db, ws, "worker-a", "evaluation", "1", handlers) as worker:
    for _ in batch.run_ids:
        worker.run_once()

with TemporaryDirectory() as directory:
    ledger = EvaluationLedger(Path(directory) / "counts.db", (batch.producer,))
    assert batch.collect(ledger) == 2
    assert batch.collect(ledger) == 0
    assert ledger.summary() == {"total": 2, "passed": 1, "failed": 1}
```

## Restart and verify

Use a persistent private ledger file on one controller host for recovery.
Use a separate ledger per database authority. The producer identifier
includes the workspace and login but does not identify the database cluster.
Keep the default replay window of 256 or larger. Campaign and unique case
IDs use 1–128 ASCII letters, digits or `_.:-`. Invalid manifests raise
`ValueError`. Pin the callbacks and fixtures to the workflow version.
Changing them requires a new version and campaign.

* Repeat `schedule` with the same authority, workspace, login, campaign,
  version and ordered tuple after interruption or once capacity returns.
  Each submission binds the entire manifest, so even a changed tail raises
  `IDEMPOTENCY_CONFLICT` on the first replay. Each case has a one-based
  sequence independent of worker identity and completion order.
* `batch.collect` checks every result before writing. A missing success
  raises `DurableError("RESULT_NOT_READY")`. Inspect `client.status(run_id)`
  for IDs in `batch.run_ids` before retrying. A failed or cancelled run
  requires investigation. An evaluator exception follows the durable pure
  retry policy and cannot count as a failed assertion.
* Malformed or mismatched results raise `ValueError`. Ledger writes commit
  individually in manifest order. Reopen the same roster and replay after
  a collector crash or SQLite error. Identical frames contribute zero to
  the returned count. A conflicting replay raises `ValueError`.
