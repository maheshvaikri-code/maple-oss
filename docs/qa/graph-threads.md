# Execution thread evidence

Local macOS, private PostgreSQL and NATS fixtures, synthetic Chrome sessions. Python scope included tests/agent_harness, tests/harness, tests/designer, tests/test_management_studio.py, tests/test_studio_*.py, tests/autonomy/test_graph_definition.py and tests/autonomy/test_workflow*.py with the Harness drill enabled. Browser checks used repository Playwright. Light and dark 1280, 1440 and 390 pixel viewports plus 2× CSS zoom, keyboard and reduced motion. See [setup](graph-threads-setup.png) and [child inspection](graph-threads.png). No production or cross-host exercise.

Selected output from the final checks and a separate local concurrency exercise

```text
1101 passed in 32.65s
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
Graph threads passed · keyboard, nested approval, pause, recovery, fork, reviewer, agent, themes and reflow
Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
16 identical starts → 1 thread, 1 charge. 16 competing advances → 1 commit, 15 stale refusals.
Agent → child fork → synthetic gate → reconstructed Lab → parent return passed. Reviewer state redacted.
Web audit passed.
Python audit covered 72 packages.
Success: no issues found in 7 source files
Designer browser walk passed
```

The concurrency exercise used 8 worker threads against one Lab and repeated start UUID and cursor values. It reconstructed the Lab object on the same private files and recreated the same offline agent definition. Independent QA exercised six running fork points, a budget stop and 210 mutated requests. Scoped mypy used explicit package bases and silent imports. Formatting, imports, scoped lint, JS parsing and Bandit at medium severity passed. The repository's pinned pip-audit ran from a temporary virtual environment against installed third-party Python distributions. These are targeted checks, not the entire repository or a production certification.
