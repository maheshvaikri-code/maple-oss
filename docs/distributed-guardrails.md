# Guarded graph execution with PostgreSQL

This private Phase 5 backend lets separate worker processes continue a typed graph. PostgreSQL keeps run ownership, checkpoints, review requests and single-use grants. A worker claims one sequential step, including its bounded parallel branches. The next step can run in another process. Branch threads run together on the claiming worker. The host schedules calls by run ID. No public service or background scheduler starts automatically.

## Execution contract

```mermaid
sequenceDiagram
    participant S as Submitter
    participant P as PostgreSQL
    participant A as Worker A
    participant R as Reviewer
    participant B as Worker B
    S->>P: Submit inputs and stable run ID
    A->>P: Claim with registry incarnation
    A->>A: Evaluate pinned policy on proposed visit
    A->>P: Save interrupted checkpoint and review binding
    R->>P: Inspect state and grant exact request
    B->>P: Claim new generation
    B->>B: Revalidate policy and checkpoint
    B->>P: Consume grant and record intent atomically
    B->>B: Invoke handler
    B->>P: Validate lease and publish result
```

Use the [local graph syntax](local-guardrails.md). Supply one immutable policy per plan. The tenant is the PostgreSQL workspace. Pin the canonical graph, rules and effect names with an explicit capability version. Pin Python implementations through your deployment process too. A changed implementation or policy needs a new version. A different fingerprint under an existing version fails. The original static compiler still refuses workflows with local boundaries.

## Synthetic invoice

The following function expects separate, authenticated Database connections for an isolated lab. The owner runs setup and grants existing logins. Never give owner credentials to workers. In an application the reviewer authenticates independently, inspects the checkpoint and decides whether to grant. The automated approval below applies only to this synthetic amount and payee.

```python
import json
from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.durable._guarded import GuardedPlan
from maple.durable.registry import Registry

def exercise(owner, client, reviewer, worker_a, worker_b, workspace):
    graph = GraphDefinition(json.dumps({
        "version": 1, "name": "invoice", "entry": "pay",
        "state": {"amount": "integer", "payee": "string", "receipt": "string"},
        "inputs": ["amount", "payee"], "required_stages": ["node.enter"],
        "nodes": {"pay": {"writes": ["receipt"], "next": "__end__"}}
    }))
    policy = StagePolicy(json.dumps({
        "schema": 1, "tenant": workspace, "revision": "r1",
        "stages": ["node.enter"],
        "rules": [{"id": "large", "stage": "node.enter", "target": "pay",
                   "effect": "require_approval",
                   "when": {"key": "amount", "op": "gte", "value": 10000}}]
    }))
    plan = GuardedPlan(graph, policy, "v1", effects=["pay"])
    owner.install()
    plan.define(owner)
    owner.grant(client.user, workspace, "submitter")
    owner.grant(reviewer.user, workspace, "approver")
    for db in (worker_a, worker_b):
        owner.grant(db.user, workspace, "worker", plan.cap)

    def advance(db, name):
        registry = Registry(db, workspace)
        token = registry.register(name, [plan.cap], ttl=60)
        try:
            return plan.step(db, "demo", name, token,
                             {"pay": lambda ctx: {"receipt": "synthetic"}})
        finally:
            registry.withdraw(name, token)

    inputs = {"amount": 10000, "payee": "demo"}
    plan.submit(client, "demo", inputs)
    if advance(worker_a, "first") != "awaiting_approval":
        raise RuntimeError("Expected review")
    pending = plan.status(reviewer, "demo")
    if pending["checkpoint"]["state"] != inputs:
        raise RuntimeError("Unexpected invoice")
    plan.approve(reviewer, "demo", pending["request_id"], ttl=60)
    if advance(worker_b, "second") != "completed":
        raise RuntimeError("Expected completion")
    return plan.status(client, "demo")["checkpoint"]["state"]["receipt"]
```

## Operations

- Install as the schema owner, then issue grants for each login that needs the new routine. Registry TTL and step lease must cover the work. Step leases are 1–300 whole seconds. Registry renewal alone does not extend a step lease. Run steps only on trusted hosts with the expected handler set. The authority enforces identity and ownership. Workers are trusted to execute the pinned evaluator and the declared implementations.
- A successful submission returns no payload. Read status by the same workspace and run ID after an uncertain response. Do not mint a second run ID to recover a lost acknowledgement. Concurrent claims can return NOT_READY. Re-read status before retrying. An expired pure step is reclaimable. Only use pure handlers when repeat execution is safe.
- The reviewer must differ from the submitter and the consuming worker. Grants expire on the database clock. An expired grant or a missing or locked reviewer permission causes another review before the handler executes. The request ID is a reference, never a substitute for the approver login. Grant status access only to principals allowed to read business state.
- Declare **every external effect** in effects. Dispatch authorization commits an intent before an opaque call. Neither a later denial nor revocation can undo a dispatched action. An expired claim with an intent enters needs_reconciliation on the next claim or operator sweep. An operator can call plan.sweep(db, run_id) after expiry, investigate the external system and use plan.resolve(db, run_id, evidence) with a non-sensitive case ID. Resolution closes the run without dispatch or a claim of success. Fence any old worker independently before undertaking corrective work.
- An operator can call plan.revoke(db) to retire a version. Claims, dispatch and publication stop on that version. Inspection and reconciliation remain available. Configure a new capability for new runs. Preserve old rows and handler versions until the backlog is reconciled. No automatic migration or data deletion is performed.
- Use named sequential node entry for approval. Parallel branches and fork sources must be pure. The engine checks run.recover on continuation from a running checkpoint and run.resume on continuation after approval. No run.retry rules, nested graphs, handler-generated pauses or external resume data. Initial input names and types must match exactly. Bound state and history to fit the 1 MiB state limit and 1.5 MiB PostgreSQL checkpoint limit. Store only permitted business state. Protect checkpoints, backups and the last 256 events available in status. Operators own access control and retention. This is a local multi-process qualification, with no remote-host or long-soak claim.

See [architecture](adr/214-distributed-guardrails.md) and [integration tests](../tests/durable/test_guarded.py).

## Registered execution

[Run a reviewed graph independently](registered-graphs.md) using an explicit PostgreSQL installation, supervisor and registered handler version. Use a dedicated fixed-workspace Studio listener for submission and progress. Project-specific design sessions and simulation approvals remain separate.
