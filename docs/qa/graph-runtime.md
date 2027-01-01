# Guarded graph qualification

## Recovery

Disposable Unix-socket PostgreSQL instances. No external systems. The worker-loss tests use a separate OS process that exits inside the registered task before it can publish. The replacement waits for the actual PostgreSQL lease to expire. Pure work completes with the original execution key. For an outstanding effect the replacement handler is never called and the run enters needs_reconciliation.

The restore test verifies the cold copy before startup and compares the restored workspace against independent evidence before consuming a pending approval once. The regression for missing guarded inventory initially reported `assert 0 == (0 + 1)`. It now detects a changed run with an unchanged count.

Scoped run with MAPLE_GRAPH_RESTORE=1, MAPLE_TEST_POSTGRES=1 and the local Harness drill enabled. Pytest targets were tests/durable, tests/designer and tests/test_studio_graph*.py. Selected output

```text
764 passed in 94.91s (0:01:34)
Success: no issues found in 4 source files
Web audit passed.
No known vulnerabilities found
Python audit covered 72 packages.
```

The Python audit used the installed third-party dependency list from the preceding Graph Designer run. No dependency manifest changes. Bandit at medium severity and the outgoing secret scan passed. These tests do not qualify standby promotion, multi-site operation or production traffic.

## Registered execution

The invoice was saved and reopened through Designer, registered with a separate handler build identifier and submitted for 12500. The first worker stopped on approval. After a PostgreSQL shutdown and restart, a separate login approved the original pending request. The replacement consumed one approval. Each handler ran once. The observer received neither the amount nor the receipt value. The executable test is in tests/durable/test_graph_restore.py. Running both [guide](../registered-graphs.md) snippets against the local fixture yielded

```text
first 2 awaiting_approval
second 1 completed
Saved graph, database restart, single approval, redacted receipt: ['prepare', 'release']
```

Chrome Playwright covered the registered runtime, Designer, graph threads, navigation, workbench and projects. Reviewed light and dark screenshots of the draft, confirmation and approval at 1280, 1440, 390 and simulated 200% zoom. Keyboard and reduced motion were exercised. A screen reader was not tested. See the [approval screenshot](registered-graphs.png). The isolated Studio exercise used a separate worker and local PostgreSQL logins. Independent QA also checked 9999, 10000 and 10001, run ID boundaries and invalid input types.

Selected verification output

```text
Graph runtime passed · typed inputs, approval, disconnect, recovery, lost receipt, both themes and reflow
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
Graph threads passed · keyboard, nested approval, pause, recovery, fork, reviewer, agent, themes and reflow
Studio navigation passed: keyboard, themes, reflow and role boundaries
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
1811 passed in 133.27s (0:02:13)
Success: no issues found in 7 source files
26 design references verified
Web audit passed.
Python audit covered 72 packages.
```

The expanded pytest selection used the recovery flags above, local PostgreSQL and loopback NATS. Targets were tests/durable, tests/designer, tests/agent_harness, tests/harness, tests/test_management_studio.py, tests/test_studio_*.py, tests/autonomy/test_graph_definition.py and tests/autonomy/test_workflow*.py. Black, isort, Flake8, mypy, Bandit at medium severity and JavaScript syntax checks covered the changed code as applicable. No production deployment or remote site test.
