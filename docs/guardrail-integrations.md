# Guardrail simulation, tracing and connector enforcement

Use Harness to check a route before connecting handlers. Attach Observe to follow the same policy in an agent, a workflow or a distributed worker. Use Connect for host-approved calls. All three integrations are opt-in on this development branch.

```mermaid
flowchart LR
  Graph[Graph and policy] --> Replay[Harness fixtures]
  Graph --> Engine[Workflow or registered worker]
  Engine --> Gateway[Connect Gateway]
  Gateway --> Extension[Approved host operation]
  Engine --> Authority[(PostgreSQL)]
  Replay -. evaluation codes .-> Trace[GuardTrace]
  Engine -. evaluation codes .-> Trace
  Gateway -. evaluation codes .-> Trace
  Authority -. status window .-> Trace
  Usage[Model usage and rate card] --> Trace
  Trace --> Ledger[(Tenant Observe ledger)]
```

## Replay an invoice without calling any tools

This example runs offline on POSIX. The sample uses a private temporary ledger and invented prices. Harness uses only fixture outputs and in-memory checkpoints. The optional observer writes metadata to the ledger.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.harness.guardrails import simulate
from maple.observe import Ledger, RateCard
from maple.observe.guardrails import GuardTrace

graph = GraphDefinition(json.dumps({
    "version": 1, "name": "invoice", "entry": "check",
    "inputs": ["amount"], "state": {"amount": "integer", "route": "string"},
    "required_stages": ["node.enter"],
    "nodes": {
        "check": {"writes": ["route"], "select": "route",
                  "routes": {"valid": "pay", "invalid": "__end__"}},
        "pay": {"next": "__end__"}
    }
}))
policy = StagePolicy(json.dumps({
    "schema": 1, "tenant": "org", "revision": "v1", "stages": ["node.enter"],
    "rules": [{"id": "large", "stage": "node.enter", "target": "pay",
               "effect": "require_approval",
               "when": {"key": "amount", "op": "gte", "value": 10000}}]
}))
inputs = {"amount": 10000}
fixtures = {"check": {"route": "valid"}}
pending = simulate(graph, policy, inputs, fixtures)
assert pending.status == "interrupted"
with TemporaryDirectory() as private:
    ledger = Ledger(Path(private) / "events.db", "org")
    trace = GuardTrace(ledger, producer="lab", trace_id="t1", agent="a1")
    accepted = simulate(graph, policy, inputs, fixtures, approve=True, observe=trace)
    assert accepted.status == "completed" and accepted.approvals == 1
    assert accepted.missing == ("check:__end__",)
    trace.model(event_id="m1", timestamp_ms=1720000000123, model="demo",
                prompt_tokens=10, completion_tokens=4,
                rates=RateCard("sample", 2, 5, 1, 1))
    assert trace.summary()["cost_nusd"] == 40

invalid = simulate(graph, policy, inputs, {"check": {"route": "invalid"}})
assert set(accepted.missing) <= set(invalid.covered)
failed = simulate(graph, policy, inputs, fixtures, fault="node_error:check")
assert failed.status == "failed" and not failed.covered
```

- Supply flat scalar inputs and outputs by leaf name, up to 64 KiB combined. Omitted leaves return an empty mapping. A node has the same fixture on each visit. The simulator accepts no executable handlers. Use synthetic values even when checking production-shaped graphs.
- Inject `outage` or `revoked` for a failed revision check or `node_error:<leaf>` for a handler failure. Replay bounds include 1,024 node entries and 128 synthetic approvals. An approval here grants no runtime authority.
- `attempted` records proposed edge targets. `covered` counts edges committed by advancing checkpoints. A failed fork contributes no committed fork edges. Child commits count independently. Limit each fork to one subgraph branch so parallel children cannot race for the remaining replay budget. Routes to the same destination and matching source and destination names in subgraphs share a coverage entry. `blocked` includes review pauses even if later approved.

## Correlate actual runs

Choose a unique opaque trace ID per run and tenant. Use the same trace ID across workers and different producer IDs. Keep the ledger directory private (0700). The host must bind the correct tenant, run and producer to each sink. Never use prompts, personal identifiers, provider keys or business data in ID fields.

1. Pass `observe=trace` to Guardrails for local agents, WorkflowGuard bindings or the Gateway. On registered workers pass it to each GuardedPlan.step call. An evaluation emits a stage, effect and reason. A review before and after resume can yield two evaluations for a single consumed grant. Unbound allows are omitted. An observer cannot authorize anything. Keep callbacks short and thread-safe. Time spent in the callback counts against the deadline, and the revision is checked again before release.
2. Call `trace.durable(plan.status(client, run_id))` from a trusted status reader. The projection ignores checkpoints, principal names, evidence, request IDs and intent keys. Poll before the latest 256 events roll over. Overlapping polls share producer guard.durable and deduplicate across workers. A dispatch intent is not proof of a completed external effect.
3. For an agent, use the same opaque run ID with AgentObserver and GuardTrace. For host-metered usage call trace.model with stable producer, event ID, timestamp, model ID, counts and rate card. Retry with identical metadata. A different producer represents a separate charge. Use one accounting source per call. Missing prices or counts leave the total unknown.
4. Read trace.summary() for retained outcome counts, decisions, transitions, token and nanoUSD totals. Each policy evaluation is a separate observation. The ledger is a bounded operational view. PostgreSQL and the Connect audit sink remain authoritative for actions. Check trace.failures on each sink for failed evaluation writes. This in-memory counter resets on restart. Retry explicit projection errors before pruning.

See [agent usage](../tests/autonomy/test_guard_observe.py) and [two-worker correlation](../tests/durable/test_guard_trace.py).

## Protect a connector or host extension

```python
import json
from maple.autonomy.guardrails import Guardrails, StagePolicy
from maple.autonomy.workflow import WorkflowContext
from maple.connect.contract import Operation, ConnectError
from maple.connect.gateway import Gateway
from maple.connect.guardrails import extension_tool, graph_node

rules = StagePolicy(json.dumps({
    "schema": 1, "tenant": "org", "revision": "v1", "stages": ["tool.before"],
    "rules": [{"id": "restricted", "stage": "tool.before",
               "effect": "deny", "target": "catalog.find",
               "when": {"key": "key", "op": "eq", "value": "blocked"}}]
}))
op = Operation("catalog.find", "Synthetic lookup", ("key",),
               lambda args, secret: "found", approval=False)
audit = []
gateway = Gateway([op], [("org", "reader", op.name)],
                  audit=lambda *row: audit.append(row),
                  guardrails=Guardrails("org", rules))
binding = dict(tenant="org", actor="reader", name=op.name)
tool = extension_tool(gateway, **binding)
node = graph_node(gateway, **binding, fields=("key",), output="answer")
assert node(WorkflowContext({"key": "public"}, "demo", "find")) == {"answer": "found"}
try:
    gateway.call("org", "reader", op.name, {"key": "blocked"})
except ConnectError as exc:
    assert exc.code == "denied"
else:
    raise AssertionError("expected refusal")
```

The example audit list is only a fixture. Configure durable auditing and host-authenticated principals for real integrations. Limit guarded operation names to 128 characters including the dot. A longer target fails closed at a bound stage. A tool.before check runs again after each successful approval or credential callback, so multiple evaluations can precede one call. The extension adapter exposes a registered operation as a Core tool. It adds no plugin loader, page access or remote permissions. Direct calls and registry tools still require exact grants and any configured approval. A required review decision at the tool boundary blocks the call. Use a sequential workflow node for resumable approval.

The graph adapter reads the operation's exact string fields and writes one scalar matching the graph schema. List effectful nodes in GuardedPlan.effects. A gateway denial may come after dispatch, and a distributed intent can precede a connector refusal. Reconcile uncertain effects before retrying. See the [distributed guide](distributed-guardrails.md).
