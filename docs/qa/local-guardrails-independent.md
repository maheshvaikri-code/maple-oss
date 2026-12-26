# Independent local guardrails QA

2026-12-25 · QA Engineer · Python 3.12.16 · c061f92..9ffad648e0636f163891569a4a47caa177c039ae

**G5 fail at 9ffad64.** Return to G3 for nested approval invalidation. This review covers stages 2–4 of [the plan](../plans/guardrails-graph-workflows.md) under [ADR 213](../adr/213-local-guarded-execution.md). Full regression and security sign-off are separate. Only scripted model responses, mock handlers and local in-memory stores were used.

## Blocking finding QA-1

An amended invoice can dispatch an obsolete approved child payment. The parent reports completion with the new amount. Child lookup reuses the interrupted child checkpoint despite the change in mapped input. Require a fresh review or refuse the mismatch before dispatch. Add a regression proving no receipt is recorded after this amendment.

Reproduction from the checkout with the environment below

```python
import json
from dataclasses import replace
from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import WorkflowGuard,Guardrails,StagePolicy
g = WorkflowGuard(Guardrails("acme", StagePolicy(json.dumps(dict(schema=1,tenant="acme",revision="v1",stages=["node.enter"],rules=[dict(id="large",stage="node.enter",target="pay",effect="require_approval")])))))
child=dict(version=1,name="child",entry="pay",state={"amount":"integer"},inputs=["amount"],nodes={"pay":{"next":"__end__"}})
parent=dict(child,name="parent",entry="review",nodes={"review":{"subgraph":child,"next":"__end__"}})
paid=[]
flow=GraphDefinition(json.dumps(parent)).compile({"pay":lambda c:paid.append(c.state["amount"])},boundary=g)
r=flow.run({"amount":10000}).unwrap()
print(r.status)
assert g.approve(r.interrupt_payload["payload"]["request_id"],reviewer="finance")
store=flow.checkpoint_store
cp=store.load(r.run_id).unwrap()
store.save(replace(cp,state={"amount":12000}),expected_version=cp.version).unwrap()
r=flow.resume(r.run_id).unwrap()
print(r.status,r.state,paid)
```

Observed

```text
interrupted
completed {'amount': 12000} [10000]
```

## Acceptance and regression evidence

| Stage | Executed checks | Outcome |
|---|---|---|
| 2 | Sync and async counting tests, edited approvals, replay, renamed handoff, models, working memory, real policy threshold probe | Pass |
| 3 | Round trip, invalid routes and unreachable nodes, collisions, missing guards, type checks, cycles, nested projection, size sweep | Pass |
| 4 | Invoice refusal, manual review, recovery, revocation, amended direct approval, contention, retries and checkpoints | Direct checks pass. Nested amendment fails QA-1 |

```sh
export PATH=/tmp/maple-durable-1223/env/bin:$PATH PYTHONPATH=$PWD
python -m pytest -o addopts= -q tests/autonomy/test_{agent_stages,graph_definition,invoice_guardrails,local_bindings,workflow_stages}.py
```

Both runs returned the same summary. pytest-asyncio also warned about unset asyncio_default_fixture_loop_scope.

```text
106 passed in 0.15s
106 passed in 0.15s
```

## Independent probes

A registered pay tool received a scripted call and one follow-up model response. A tool.before policy denied integer amounts at or above 10000. Remaining responses count calls the agent avoided. Graph acceptance vectors use max_steps 0, 1, 2, 99999, 100000, 100001 and names of length 0, 62, 63, 64 followed by a euro sign. The length test pads a valid definition with spaces. The guide result comes from executing the first Python block in docs/local-guardrails.md. The final three lines exercise outstanding requests with unique run IDs.

```text
sync 9999 calls 1 remaining 0
sync 10000 calls 0 remaining 1
sync 10001 calls 0 remaining 1
sync True calls 0 remaining 1
sync None calls 0 remaining 1
async 9999 calls 1 remaining 0
async 10000 calls 0 remaining 1
async 10001 calls 0 remaining 1
async True calls 0 remaining 1
async None calls 0 remaining 1
max_steps [False, True, True, True, True, False]
name [False, True, True, False, False]
state 255 True
state 256 True
state 257 False
nodes 1023 True
nodes 1024 True
nodes 1025 False
branches 7 True
branches 8 True
branches 9 False
length 1048575 True
length 1048576 True
length 1048577 False
depth 7 True
depth 8 True
depth 9 False
guide completed [10000]
1023 paused
1024 paused
1025 review capacity exhausted
```
