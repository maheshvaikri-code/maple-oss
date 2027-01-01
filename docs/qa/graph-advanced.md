# Graph Designer qualification

The Python run used private PostgreSQL sockets, loopback NATS, graph restore and the Harness drill. Targets included durable execution, Designer, Agent Harness, test Harness, Management Studio, Studio modules, graph delivery, components, operations and autonomy graph and workflow tests. The passing rerun followed the final storage fixes.

Twelve browser scripts ran with repository Playwright and local Chrome. The home test ran again with a regression for repairing a partially edited draft. The matrix included keyboard use, reduced motion, 390, 1280 and 1440 pixel widths, 200% CSS zoom, light and dark themes, disconnects and failed requests. See [canvas](graph-advanced-canvas.png) and [debugger](graph-advanced-debugger.png). No manual screen reader, other browser engines, real tenants, cross-host trials or production systems were exercised.

Black, isort, Flake8 and mypy covered eight Python files. Bandit checked the Studio service modules and lifecycle at medium severity and higher. JavaScript syntax checks covered 13 modules. The web and Python audit checks used existing local reports. No new online dependency scan was performed.

Selected output

```text
1824 passed in 147.97s (0:02:27)
Graph components passed · saved route, guarded tests, failure and retry, keyboard, themes and reflow
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
Worker controls passed · independent key, pause, resume, admission, event timing, retry, themes and keyboard
Graph canvas passed · multi-select, move, align, guarded paste, undo, overview, pinned diff, nested stepping, breakpoint, trace and fork
Graph threads passed · keyboard, nested approval, pause, recovery, fork, reviewer, agent, themes and reflow
Graph lifecycle passed · saved simulation, independent release and run approvals, key retry, reopened receipt, keyboard, themes and reflow
Composition passed · typed bindings, two inserts, fork, join, selector, terminal rewiring, mapped rules, effects, collisions, limits and isolation
Graph runtime passed · typed inputs, approval, disconnect, recovery, lost receipt, both themes and reflow
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
Graph home passed · draft recovery and repair, comments, promotion, staging isolation and reflow
```
