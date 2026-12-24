# Run a static Workflow on durable workers

This private preview uses a Workflow to declare topology. The deployment
owner pins the stage definition in PostgreSQL. Each worker binds a local
subset of vetted, synchronous, pure handlers. Use synthetic data during
qualification. No Python code travels with a submitted request.

The example assumes an installed, isolated authority, a dedicated workspace
`ws`, an owner connection `owner`, a `DurableClient` named `client` with
submitter access there and a connection `worker_db` with the `report@v1`
worker grant.

```python
from maple.autonomy.workflow import Workflow
from maple.durable._graph import compile_graph, pure_node

graph = Workflow("report")
for name in ("read", "double", "add", "join"):
    graph.add_node(name, pure_node).unwrap()
graph.set_entry_point("read").unwrap()
graph.add_fan_out("read", ["double", "add"], "join").unwrap()
plan = compile_graph(graph, "v1")

plan.define(owner, ws)
receipt = plan.submit(client, "example-1", 3)
handlers = {
    "read": lambda payload, prior, key: payload,
    "double": lambda payload, prior, key: prior["read"] * 2,
    "add": lambda payload, prior, key: prior["read"] + 1,
    "join": lambda payload, prior, key: list(prior.values()),
}
with plan.worker(worker_db, ws, "worker-a", handlers) as worker:
    while worker.run_once():
        pass
assert client.result(receipt["run_id"]) == {"join": [6, 4]}
```

After an upgrade rerun `Database.install()` then repeat the intended worker
grants. Before registering, the worker compares its plan to the authorized
definition. Wrong order, missing definition or no matching worker grant
returns `PLAN_MISMATCH` to a caller with function access.

For multiple workers, deploy the same compiled topology and version to each
worker with distinct agent IDs. Supply only its local handlers. Ensure every
stage has coverage. An idle poll means that worker had no claimable task.
Use `client.status(run_id)` to check for completion. An identical submission
from the same principal in the same workspace returns the original receipt.
Reusing its request key for different input raises `IDEMPOTENCY_CONFLICT`.

## Execution boundaries

- `pure_node` marks a node for durable execution only. Do not call
  `Workflow.run` on this graph. Handlers receive the original JSON payload,
  the preceding stage's output by name (empty at entry), and a stable task
  key. Branches see the source output. A join waits for all branches and
  receives their outputs in declaration order. Pass any state needed later
  through the intervening stages.
- Execution can repeat after failure or lease loss. Purity is a deployment
  responsibility. Use a new version when changing either handler behavior
  or topology. PostgreSQL detects changes to the stage definition under a
  pinned version, including branch order. It cannot verify local code.
- Compile before admitting work. Direct edges, terminal nodes and static
  fan-out groups with a single join are supported. Workflow step and branch
  limits apply alongside the durable limits of 64 stages, 16 actions per
  stage and 65,536 bytes per encoded plan, input or individual output.
- Cycles, conditional routing, nested fan-out inside branches, ordinary
  callbacks, child workflows, custom retry policies, journals, custom
  checkpoint stores and nondefault state limits raise `UNSUPPORTED_GRAPH`.
  The durable authority owns retries and recovery. Invalid durable names,
  versions and oversized plans follow the existing durable validation rules.

See [the integration test](../tests/durable/test_graph.py) for recovery
after a lost claim under two worker login identities and both branch orders.
