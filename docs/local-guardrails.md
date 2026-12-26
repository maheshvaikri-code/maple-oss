# Guardrails and graph workflows on one host

Use a versioned JSON definition to select named Python handlers from a trusted local registry. The existing Workflow engine executes the graph. Graph data cannot supply executable code. Keep the registry, policy, reviewer and checkpoint store under host control.

## A payment that waits for review

This example appends to a list. It never sends money. Run it from this checkout.

```python
import json
from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard

policy = StagePolicy(json.dumps({
    "schema": 1, "tenant": "acme", "revision": "v1",
    "stages": ["node.enter"],
    "rules": [{"id": "large", "stage": "node.enter", "target": "pay",
               "effect": "require_approval",
               "when": {"key": "amount", "op": "gte", "value": 10000}}]
}))
gate = WorkflowGuard(Guardrails("acme", policy))
definition = GraphDefinition(json.dumps({
    "version": 1, "name": "invoice", "entry": "pay",
    "state": {"amount": "integer"}, "inputs": ["amount"],
    "required_stages": ["node.enter"],
    "nodes": {"pay": {"next": "__end__"}}
}))
receipts = []
flow = definition.compile(
    {"pay": lambda ctx: receipts.append(ctx.state["amount"])}, boundary=gate
)
run = flow.run({"amount": 10000}).unwrap()
assert run.status == "interrupted" and not receipts
# In an application, authenticate the reviewer and show the exact proposed
# state from the trusted checkpoint before granting the request.
granted = gate.approve(run.interrupt_payload["request_id"], reviewer="finance")
if granted:
    result = flow.resume(run.run_id).unwrap()
    assert result.status == "completed" and receipts == [10000]
else:
    raise RuntimeError("Approval unavailable")
```

The [full invoice test](../tests/autonomy/test_invoice_guardrails.py) exercises more routes.

```mermaid
flowchart LR
  Start --> Supplier & Duplicate
  Supplier & Duplicate --> Decide
  Decide -->|invalid| Reject
  Decide -->|mismatch| Manual
  Manual -->|verified| Gate
  Decide -->|valid| Gate
  Gate -->|blocked| Fail
  Gate -->|large| Review
  Review -->|resume and recheck| Gate
  Gate -->|allowed| Receipt
```

## Graph contract

Version 1 declares state keys as integer, number, string or boolean. Supply exactly the input keys. Nodes return exactly their declared writes. Use next for a direct route or select a freshly written string with routes mapping allowed labels to destinations. Use __end__ to finish. A fork names parallel branches and a join node. Branch nodes omit routing. Fork and branch writes must be disjoint. A subgraph contains another definition with matching input and output keys. Cycles require an explicit max_steps. See [executable definitions](../tests/autonomy/test_graph_definition.py).

The workflow name includes a digest of the canonical definition and whether a host boundary was supplied. A guarded checkpoint includes an initial_digest of its starting state. The engine refuses to reuse a child checkpoint if the mapped parent inputs have changed. Reconcile the old child before beginning a new run. Keep handlers pinned too. Changes to Python implementations do not change the digest. Required stages check the presence of a stage binding. The trusted host must verify policy targets and predicates cover the intended actions.

## Choosing a boundary

For agents, set AutonomousConfig.guardrails to Guardrails with the [stage policy](guardrails-foundation.md) for this agent. Use run.start and run.end, model.before and model.after, tool.before and tool.after, handoff.before and handoff.after, memory.read and memory.write. Only allow proceeds. Approval-required decisions block here even when the tool has an earlier approval. Handoff checks rely on host-registered delegation or handoff tags. Guard the receiving agent separately.

| Agent stage | Policy target | Input to the facts callback |
|---|---|---|
| run.start and run.end | Agent ID | Goal description or parsed result |
| model.before and model.after | Configured model name | Messages or model response |
| tool.before and tool.after | Registered tool name | Effective arguments or tool result |
| handoff.before and handoff.after | Registered delegation tool name | Effective arguments or tool result |
| memory.read and memory.write | Agent ID or built-in state tool name | Working memory query, proposed entry or state arguments |

Use policy-compatible names for protected targets. The default projection reads matching top-level keys. For example, use this binding in the host's AutonomousConfig to deny a particular tool when its integer amount reaches 10,000 minor units.

```python
import json
from maple.autonomy.guardrails import Guardrails, StagePolicy

guardrails = Guardrails("acme", StagePolicy(json.dumps({
    "schema": 1, "tenant": "acme", "revision": "v1",
    "stages": ["tool.before"],
    "rules": [{"id": "limit", "stage": "tool.before", "target": "pay",
               "effect": "deny",
               "when": {"key": "amount", "op": "gte", "value": 10000}}]
})))
assert guardrails.check("tool.before", "pay", {"amount": 10000}).effect == "deny"
```

Guarded agent runs serialize tool dispatch and suppress model chunk events and decision logs. The working memory gates do not cover session history or checkpoint storage. An approval consumed before a blocked tool result may have no replayable outcome. Reconcile it before issuing another request.

For workflows, pass WorkflowGuard as boundary. Use node.enter before dispatch and node.exit or state.commit on proposed state. Edge targets use source:destination. Check fork.start, branch.start and join.commit for parallel work. Use checkpoint.save, run.resume, run.retry and run.recover for persistence and re-entry. Only sequential node entry supports policy review.

WorkflowGuard reads state facts. It reserves step_count and retry_count (zero-based) and visit_count (one plus the number of committed appearances of this node). For example, a node.enter rule targeting the second and later visits uses `{"key":"visit_count","op":"gte","value":2}`. These counters take precedence over matching keys in state. The review binds the resume payload, but state predicates cannot read it. Validate human input in a dedicated node before routing. Pass no resume value for an out-of-band approval.

```mermaid
sequenceDiagram
  participant H as Trusted host
  participant W as Workflow
  participant G as WorkflowGuard
  participant N as Handler
  H->>W: Run invoice
  W->>G: Evaluate node.enter
  G-->>W: Pause with request ID
  W-->>H: Interrupted checkpoint
  H->>G: Grant after review
  H->>W: Resume
  W->>G: Check current policy and state
  G-->>W: Consume matching grant once
  W->>N: Execute
  N-->>W: Proposed updates
  W->>G: Check output, route and checkpoint
  W-->>H: Return result
```

## Operating limits

- Supply current_revision as a trusted synchronous lookup to detect revocation. The default pins the local policy. A changed revision blocks progress. Reconcile pending work before rebinding. Use facts(stage, target, value) to extract bounded scalar facts from complex agent values. The timeout is cooperative.
- The host authenticates reviewers and controls access to approve. A request ID alone is insufficient. Keep a separate guard per tenant and actor. Grants live in memory and expire. After restart, review pending work again. Workflow checkpoints can contain business data. Secure the store separately.
- A post-action denial cannot reverse a side effect. Use idempotent handlers and reconcile uncertain outcomes before recovery. Run one owner per local run. Static distributed compilation rejects guarded workflows. For persistent review and worker leases use the separate [guarded PostgreSQL backend](distributed-guardrails.md). Audit export and a visual editor remain [later phases](plans/guardrails-graph-workflows.md).
