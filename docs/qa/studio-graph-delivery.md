# Graph delivery qualification

The exercise covered a real local PostgreSQL cluster and separate worker, synthetic handlers, duplicate admission, quota exhaustion, rejected releases, wrong keys, saved-version evidence, production refusal, project routing and browser receipt recovery. See [review findings](../reviews/studio-graph-delivery.md) and [screenshots](../studio-graph-delivery.md). The browser matrix produced 48 captures across six states, two themes, 1440, 1280, 390 and simulated 200% zoom. Keyboard and reduced motion were exercised. No manual screen reader evaluation.

Python targets were tests/durable, tests/designer, tests/agent_harness, tests/harness, tests/test_management_studio.py, tests/test_studio_*.py, tests/test_graph_delivery_service.py, tests/autonomy/test_graph_definition.py and tests/autonomy/test_workflow*.py with local PostgreSQL, loopback NATS, Harness drill and graph restore enabled. Black, isort, Flake8 and mypy checked changed Python files. Bandit at medium severity checked the service and HTTP handler. Seven changed JavaScript modules passed syntax checks. The web and Python dependency report checks used existing local audit evidence. No new online scan.

Selected real output

```text
1815 passed in 139.62s (0:02:19)
Graph lifecycle passed · saved simulation, independent release and run approvals, key retry, reopened receipt, keyboard, themes and reflow
Graph runtime passed · typed inputs, approval, disconnect, recovery, lost receipt, both themes and reflow
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
Graph threads passed · keyboard, nested approval, pause, recovery, fork, reviewer, agent, themes and reflow
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
```
