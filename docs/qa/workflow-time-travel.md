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
