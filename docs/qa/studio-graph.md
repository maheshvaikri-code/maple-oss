# Studio Graph Designer qualification

Local macOS lab with disposable PostgreSQL, NATS and Chrome. Python scope included tests/agent_harness, tests/harness, tests/designer, tests/test_management_studio.py and tests/test_studio_*.py. Browser checks used the repository Playwright. The designer exercise covers keyboard connections and Escape focus, startup failure, a lost simulation response, reviewer inspection and interrupted and complete paths. Light and dark captures at 1440, 1280 and 390 CSS pixels and 1280 with CSS zoom 2 used reduced motion. Screenshots of the [editor](studio-graph.png) and [coverage](studio-graph-coverage.png) are synthetic. No screen-reader certification or live workloads.

Selected command output

```text
994 passed in 31.99s
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
Composition passed · typed bindings, two inserts, fork, join, selector, terminal rewiring, mapped rules, effects, collisions, limits and isolation
Designer browser walk passed
Success: no issues found in 6 source files
26 design references verified
```
