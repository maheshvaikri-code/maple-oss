# Investigate a registered workflow

Use `WorkflowTimeline` to ask what would have happened if a different value, route or model had been selected. A **replay** reads the exact saved state. A **rerun** executes successors in a new run. A **fork** applies a permitted edit first. Each operation preserves the original. The [Studio procurement debugger](time-travel.md) continues to use its fixed offline scenario.

```mermaid
flowchart LR
    R[Registered factory] --> A[Initial state]
    A --> B[Price calculated]
    B --> C[Original proposal]
    B --> D[Edited amount or model]
    D --> E[Alternative proposal]
    C --> F[Compare]
    E --> F
    H[Sanitized import] --> I[Inspection only]
```

## Try a fork

Use a source checkout with Python 3.11+, the existing durable extra and PostgreSQL 17 binaries on PATH. Run as an unprivileged local user. The test helper disposes of its own private database on exit. This example needs no model or site credentials.

```python
from maple.autonomy.workflow import Workflow
from maple.timetravel import WorkflowTimeline
from tests.time_travel_lab import cluster

def pricing(model):
    workflow = Workflow("pricing")
    workflow.add_node("price", lambda ctx: {"amount": ctx.state["units"] * 10}).unwrap()
    workflow.add_node("tax", lambda ctx: {"tax": ctx.state["amount"] // 5}).unwrap()
    workflow.set_entry_point("price").unwrap()
    workflow.add_edge("price", "tax").unwrap()
    workflow.add_edge("tax").unwrap()
    return workflow

with cluster() as db:
    ops = WorkflowTimeline(db, "lab", "operator", role="archivist")
    ops.install()
    runner = WorkflowTimeline(db, "lab", "analyst", role="runner")
    runner.register("pricing", "v1", pricing, editable=("amount",))
    root = runner.run("pricing", {"units": 2}, key="baseline")
    print(runner.replay(root["id"], 1)["state"])
    child = runner.fork(root["id"], root["digest"], 1, {"amount": 25}, key="what-if")
    print(runner.compare(root["id"], child["id"])["changed"])
    assert runner.get(root["id"]) == root
```

The selected state has 2 units and an amount of 20. Only tax needs recalculation. The final differences are amount and tax.

## Choose a boundary

| Operation | What happens |
| --- | --- |
| `history()`, `lookup(key)`, `get(id)` | List active summaries, locate a request or load the full record. A pending reservation has no completed evidence. |
| `replay(id, index)` | Read a zero-based frame. Index 0 starts the segment. A child carries its parent's ID, digest and origin index. |
| `rerun(id, digest, index, key=..., model=...)` | Start a fresh segment with the stored next node. Reaching an interruption asks again. An unchanged terminal checkpoint has no successors. |
| `fork(id, digest, index, changes, key=..., as_node=..., model=...)` | Apply top-level editable fields. Configure optional `reducers={"tags": operator.add}` for accumulation and `routes=("choose",)` to allow explicit routing as a node. |
| `resume(id, digest, answer, key=...)` | Answer a final interruption in a new segment. The original stays paused. |
| `compare(left, right)` | Compare the final states of two runs. Inspect individual frames for intermediate changes. |

Re-register the same factory and revision after restarting a runner. Supply a **fresh** Workflow per invocation. Bump the revision for any change to code, model policy, reducers or routes. Readers require no factory. Keep a unique tenant-wide request key per intent. An identical completed retry returns existing evidence. A conflicting or unfinished request fails closed. Inspect the key after a lost response. A crash between reservation and completion may leave permanent pending evidence. Investigate before initiating any new request. There is no automatic redispatch or exactly-once guarantee for external work.

## Substitute a local model

```sh
python -m tests.workflow_timeline_lab --model qwen3-1.7b
```

This explicit opt-in sends a fixed synthetic returns question to the existing Workspace adapter on 127.0.0.1 port 6930. It compares an offline run with a child from the prepared checkpoint, inspects the result and repeats the same request. Output contains call names and usage only. The disposable journal contains the draft. The other supported lab selection is qwen3-8b. A host can restrict a registration with `models=("offline", "qwen3-1.7b")`. Model choice is a label passed to the trusted factory. Only the factory implements inference.

## Import and retain evidence

Use a trusted offline exporter. Verify source ownership and inspect the contents of **each** approved field, including string values and identifiers. Start with native checkpoint dictionaries from one ordered workflow history. Transfer only the resulting bytes over a trusted channel. An unkeyed checksum detects accidental corruption. It cannot authenticate a sender.

```python
from maple.timetravel import export_history

fields = ("amount",)
raw = export_history("lab", "pricing-sample", root["payload"]["frames"], fields)
record = ops.import_history(raw, fields, key="sample-1")
ops.hold(record["id"], True)
archived_ids = ops.sweep(90)
ops.hold(record["id"], False)
ops.archive(record["id"])
assert ops.get(record["id"], archived=True) == record
ops.restore(record["id"])
print(ops.audit())
```

Run inside the same database context. Imports are inspection-only even if names match a registration. Archiving hides a record from active queries and blocks new branches from it. A hold prevents archival. Zero days selects all eligible records. Each descendant is a separate record. Archiving does not scrub inherited values, cancel an existing reservation, delete evidence or recover disk space.

## Trust and deployment limits

Use a dedicated non-production journal. The host authenticates callers, binds tenant, actor and role and protects database access. The default reader can see active state across its tenant. The runner adds execution and the archivist manages installation, imports and retention. These Python roles are privileged host configuration. Never pass caller-selected roles, factories or database parameters through an endpoint. Registered Python runs in process with host privileges. Use only reviewed, synthetic, side-effect-free simulations and the explicit loopback model exception. Keep secrets and real customer data out of states, decisions, errors and prompts.

See [the qualification matrix](qa/workflow-time-travel.md) and [ADR 266](adr/266-workflow-time-travel.md). Live multi-host operation and production recovery remain outside this lab.

## Troubleshoot a missing result

1. Use `lookup(key)` from the original tenant. If the request is absent, confirm the tenant, database and archive view with an archivist before considering another submission.
2. If `pending` is true, the reservation committed. The handler may still be running or may have exited at any point before the result committed. Check the worker and correlate the request ID with `audit()`. Do not issue a fresh key as an automatic fallback. Pending reservations survive the retention sweep.
3. For a finished request use `get(id)` and inspect the last frame's status. A recorded failure is a finished request. Retrying the same request returns that recorded failure. Unresolved or failed frames cannot seed new execution.
4. If the digest is stale, refetch the original and verify which record you meant to branch from. If the workflow revision is missing, load the reviewed registration for that revision. Never relabel newer code to force acceptance.
5. If the parent is archived, an archivist can review it using `get(id, archived=True)` and restore it if appropriate. History and lookup use the same exclusive archived view.

## Limits to plan for

| Resource | Limit or behavior |
| --- | --- |
| Native segment | 4 MiB serialized journal payload including frame history. Native state budgets also apply. A late overflow can leave a pending request. |
| Nested workflows | Use fresh in-memory child stores. Ordinary nested approvals preserve interrupted child progress on explicit resume. Rerunning the parent step can run child preparation again. Nested parallel interruption resume is refused. |
| Import v1 | Up to 1,024 contiguous frames, 1 MiB canonical JSON and 64 approved scalar fields. Strings up to 1,024 UTF-8 bytes, signed 64-bit integers, finite floats, booleans and null are supported. Private child snapshots and interrupt metadata are omitted. |
| Tenant, actor and request key | Each uses 1–256 printable UTF-8 bytes with no surrounding whitespace. Import identifiers have a narrower identifier syntax. Use short identifiers such as `lab` for interchange. |
| Retention | Age starts at reservation. The journal serializes writes per tenant. History and audit return complete lists. Limit the size of long-lived labs and monitor storage independently. |
