# Conditional workflows

`maple.durable._conditional.ConditionalPlan` is a private adapter for a
single choice followed by one keyed external action. It uses the existing
durable authority and grants. The static graph compiler is unchanged.

## Install and run

For a synthetic shipping trial, give the submitter a workspace submitter
grant and the worker a `shipping@1` worker grant. Keep the definition owner
separate. Supply trusted local provider functions `standard` and `express`
that each accept the original payload and an idempotency key.

```python
from maple.durable._conditional import ConditionalPlan

plan = ConditionalPlan("shipping", "1", ("standard", "express"))
plan.define(owner_db, client.workspace)
receipt = plan.submit(client, "parcel-42", {"priority": True})


def select(payload):
    if type(payload) is not dict or type(payload.get("priority")) is not bool:
        raise ValueError("expected a priority flag")
    return "express" if payload["priority"] else "standard"


with plan.worker(
    worker_db, client.workspace, "node", select,
    {"standard": standard, "express": express},
) as worker:
    worker.run_once()
    worker.run_once()

status = client.status(receipt["run_id"])
```

Each poll handles at most one available task across the workspace for this
capability. Check the run state before reading `client.result(run_id)`.
Success returns `{"effect": {"route": "express", "result": ...}}` for this
input. Keep the wrapped result within 65,536 bytes of UTF-8 JSON.

Use 1–16 distinct route names matching `[A-Za-z0-9_.-]{1,128}`. The first
step name includes a digest of the sorted route set. Workers must match the
installed plan and bind every route. Trusted deployment owners must bump
the version when changing the selector, handler code or provider bindings.
The digest covers names alone. Only grant worker access to trusted code.

## Retry and reconciliation

The selector must be deterministic, side-effect free and validate its
input. It may repeat until its output commits. An unknown selection fails
that attempt and exhausts the pure retry budget without dispatch. After
commit, replacement workers use the stored selection and validate it again.
Resubmit with the same login, workspace, key, workflow, version and JSON
payload to recover a receipt. Changing the payload raises
`IDEMPOTENCY_CONFLICT`.

The effect handler must enforce a timeout and send the supplied task ID
unchanged as the provider key. Require atomic provider deduplication,
including concurrent calls, and retain receipts beyond the five-minute
retry window plus any in-flight work. The authority permits up to three
attempts. A crash after provider commit can repeat the call. Lease fencing
protects workflow completion and cannot guarantee exactly-once delivery.

For `needs_reconciliation`, stop dispatch. Look up the active task ID in
the provider ledger and verify the route, request and result. Leave the
run paused if evidence is missing or conflicting. Only after confirmed
success should an operator call
`client.resolve(run_id, status["revision"], reason, {"route": route, "result": result})`.
Use fresh status and a non-sensitive reason. Resolution records the verified
output without another provider call.

Run `python -m pytest tests/durable/test_conditional.py` with
`MAPLE_TEST_POSTGRES=1` and database settings for a disposable local
PostgreSQL cluster. The recovery test simulates lease loss after a separate
SQLite ledger commits. It provides no evidence about a live provider.
