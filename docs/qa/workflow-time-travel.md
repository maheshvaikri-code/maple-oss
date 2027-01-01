# Workflow Time Travel qualification

## Behavioral reference

Tested LangGraph 1.3.6 in a separate temporary Python environment. Compare [LangGraph replay and fork](https://docs.langchain.com/oss/python/langgraph/use-time-travel) and [checkpoint persistence](https://docs.langchain.com/oss/python/langgraph/persistence) with MAPLE's `test_reference_sequence` in [the integration suite](../../tests/test_workflow_timeline.py). No LangGraph dependency is needed by MAPLE.

| Behavior | LangGraph experiment | MAPLE acceptance test |
| --- | --- | --- |
| Read previous state | get_state on saved config | replay at index 1 returns amount 20 |
| Run successors | invoke from config before propose | rerun skips prepare and repeats review |
| Edit and route | update_state as prepare, add reducer | fork with explicit allowed route and reducer |
| Pause and answer | interrupt and Command | WorkflowPause and resume on a new child |
| Terminal checkpoint | no extra node calls | rerun preserves the handler count |
| Nested work | See LangGraph subgraph checkpoint configuration | Checkpoint at parent step boundaries and retain interrupted child progress. No arbitrary selection of internal child steps. |
| Additional lab controls | Outside reference experiment | Tenant journal, reservations, model allowlist, read-only import, reversible archival and holds |

The test compares observable results. The APIs and persistence backends differ. In particular, MAPLE separates passive replay from active rerun and uses an explicit registration for edit reducers. This is a narrow functional check. It does not benchmark throughput, prove compatibility with LangGraph applications or establish broader product superiority.

<details>
<summary>Reproduce in a separate environment with langgraph==1.3.6</summary>

```python
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command
from typing import TypedDict, Annotated
from importlib.metadata import version
import operator


class State(TypedDict):
    amount: int
    proposal: str
    tags: Annotated[list[str], operator.add]
    decision: str


calls = []


def prepare(s):
    calls.append("prepare")
    return {"amount": 20, "tags": ["old"]}


def propose(s):
    calls.append("propose")
    return {"proposal": str(s["amount"])}


def review(s):
    calls.append("review")
    return {"decision": interrupt("Keep?")}


g = StateGraph(State)
for f in (prepare, propose, review):
    g.add_node(f)
for a, b in zip(
    [START, "prepare", "propose", "review"], ["prepare", "propose", "review", END]
):
    g.add_edge(a, b)
app = g.compile(checkpointer=InMemorySaver())
cfg = {"configurable": {"thread_id": "synthetic"}}
app.invoke({"tags": []}, cfg)
old = next(s for s in app.get_state_history(cfg) if s.next == ("propose",))
app.invoke(None, old.config)
assert app.get_state(cfg).interrupts
fork = app.update_state(old.config, {"amount": 25, "tags": ["new"]}, as_node="prepare")
app.invoke(None, fork)
assert app.get_state(cfg).interrupts
app.invoke(Command(resume="ok"), cfg)
final = app.get_state(cfg)
print(version("langgraph"), final.values, calls)
assert final.values == {
    "amount": 25,
    "tags": ["old", "new"],
    "proposal": "25",
    "decision": "ok",
}
assert app.get_state(old.config).values["amount"] == 20
before = list(calls)
app.invoke(None, final.config)
assert calls == before
print("terminal unchanged")
```

Observed output

```text
1.3.6 {'amount': 25, 'proposal': '25', 'tags': ['old', 'new'], 'decision': 'ok'} ['prepare', 'propose', 'review', 'propose', 'review', 'propose', 'review', 'review']
terminal unchanged
```
</details>

## Reproduce MAPLE checks

Run from the source checkout with the test dependencies, PostgreSQL 17 binaries, an unprivileged account and no production credentials.

```sh
python -m pytest -q -o addopts= tests/test_timeline_*.py tests/test_workflow_timeline.py
```

The network test creates a private PostgreSQL endpoint on loopback with temporary credentials and a temporary certificate. Independent processes compete for one branch and a new reader checks the result. This is a local network test only. Live multi-host qualification is deferred.

## Local evidence

The opt-in Qwen trial used only the fixed synthetic returns question. It captured one upstream invocation, one offline answer and one live answer. Reading the result and retrying the completed child made no extra inference request. The latency below is a single observation. A separate stubbed HTTP 503 test verifies failure recording without redispatch. No model quality or speed ranking is implied.

```text
$ python -m tests.workflow_timeline_lab --model qwen3-1.7b
{"calls": ["prepare", "offline", "qwen3-1.7b"], "usage": {"latencyMs": 784, "promptTokens": 91, "completionTokens": 34, "costNusd": null, "model": true}, "identicalRetry": true}
```

The [Python guide](../workflow-time-travel.md) ran on a disposable cluster, including the import, hold, archive, restore and audit example. Selected output

```text
{'units': 2, 'amount': 20}
['amount', 'tax']
```

At 563d387c the focused regression included both timeline profiles, native workflow, Durable graph and application gate checks. Black, isort, Flake8, mypy and Bandit at medium severity or higher ran on the changed files. The environment lacked a local build backend and advisory scanner. An isolated build using the declared backend and a separate pip-audit 2.10.1 environment completed both checks. The dependency report covered the lab's 72 installed third-party packages. The wheel import probe ran outside the checkout. Nothing was published.

```text
201 passed in 17.59s
13 files would be left unchanged.
0
Success: no issues found in 13 source files
No known vulnerabilities found
Python audit covered 72 packages.
Successfully built maple-oss
Successfully installed maple-oss-2.2.0
maple.timetravel._timeline maple.timetravel export_history
```

Independent [code review](../reviews/workflow-time-travel.md), [security review](workflow-time-travel-security.md) and [QA](workflow-time-travel-independent.md) record the initial defects and repeat checks. Six regression cases failed before the fixes. Afterward the engine and import suite passed, including a valid 64-branch commit.

```text
6 failed, 2 passed, 60 deselected in 0.05s
68 passed in 0.07s
```

## Lost worker probe

A disposable child process reserved a request and exited from the first handler before any result could commit. A new process attempted the identical request. It observed a pending reservation, never entered the handler and left only the original reservation in the audit log. A zero-day sweep archived nothing. To reproduce, run the following in an unprivileged source checkout with PostgreSQL on PATH. The forced exit applies only to the new Python subprocess.

```python
import subprocess
import sys
from tests.time_travel_lab import cluster
from maple.timetravel import WorkflowTimeline

worker = """
import os, sys
from maple.autonomy.workflow import Workflow
from maple.durable import Database
from maple.timetravel import WorkflowTimeline

def factory(model):
    def calculate(ctx):
        print("entered", flush=True)
        os._exit(67)
    graph = Workflow("loss")
    graph.add_node("calculate", calculate).unwrap()
    graph.set_entry_point("calculate").unwrap()
    graph.add_edge("calculate").unwrap()
    return graph

db = Database("owner", "maple_time_travel", unix_sock=sys.argv[1])
client = WorkflowTimeline(db, "red", "analyst", role="runner")
client.register("loss", "v1", factory)
try:
    client.run("loss", {}, key="once")
except RuntimeError:
    assert client.lookup("once")["pending"]
    print("blocked")
"""
with cluster() as db:
    ops = WorkflowTimeline(db, "red", "ops", role="archivist")
    ops.install()
    results = []
    for _ in range(2):
        p = subprocess.run([sys.executable, "-c", worker, db.unix_sock],
                           text=True, capture_output=True, timeout=15)
        results.append((p.returncode, p.stdout.strip()))
    assert results == [(67, "entered"), (0, "blocked")], results
    assert ops.sweep(0) == []
    assert ops.lookup("once")["pending"]
    events = [e["action"] for e in ops.audit()]
    assert events == ["reserve"]
    print(results, events)
```

```text
[(67, 'entered'), (0, 'blocked')] ['reserve']
```

The same 86 timeline cases also ran against the installed wheel from a temporary working directory. The test harness resolved MAPLE from the wheel target first and used the source checkout only for tests and test support.

```text
/tmp/maple66/wheelcheck/maple/timetravel/__init__.py
86 passed in 7.68s
```

## Full Python regression

The initial run started before the review fixes. A second independent run used the corrected code and added eight regression cases. Both used private PostgreSQL sockets and a loopback NATS broker with the harness drill enabled. The initial result was

```text
7305 passed, 7 skipped, 5 subtests passed in 453.47s (0:07:33)
```

For additional coverage I ran serialization with Protobuf 7.37.1 in a temporary target and configuration fidelity in an isolated installation without the NATS driver. These exercise five environment-dependent cases skipped by the main environment. Two security-policy assertions apply only to transports declaring that enforcement capability. The suite intentionally skips them for other transports.

```text
$ python -m pytest -o addopts= -q -rs tests/core/test_serialization.py
29 passed in 0.12s
$ python -m pytest -q -o addopts= -rs tests/broker/test_broker_config_fidelity.py
22 passed in 0.23s
```

Final run on the corrected implementation at 563d387c, with MAPLE_TEST_POSTGRES=1, MAPLE_TEST_HARNESS_DRILL=1 and the disposable broker and database configured

```text
$ python -m pytest -o addopts= -q -rs
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7313 passed, 7 skipped, 5 subtests passed in 433.66s (0:07:13)
```
