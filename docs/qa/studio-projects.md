# Studio project qualification

Scoped macOS run with local PostgreSQL, NATS, the Harness drill and Chrome. The persistent listener was exercised on disposable SQL fixtures. No user business database was contacted. No repository-wide test, screen-reader certification or production rollout.

## Final Python and browser evidence

The Python command was python -m pytest -o addopts= -q -rs tests/agent_harness tests/test_management_studio.py tests/test_studio_*.py with the local fixtures enabled. Browser runs used Node and the repository Playwright. The private persistent listener check used a temporary local browser probe.

```text
866 passed in 28.25s
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
Harness workspace passed · definition, checkpoint, resume, automatic steps, separate approval, artifacts, branching, denial, cancellation, tool permission, citation repair, custom quotes, conflict recovery, themes, reflow
Persistent listener browser passed · initial denial, grant, read, unbound production, revocation
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
```

Verified stale HTTP 409 recovery, retained draft, keyboard focus return, reduced motion, Chrome at 390, 1280 and 1440 pixels, both themes and 200% CSS zoom. Inspected the [create dialog](studio-project-create.png) and [staging settings](studio-project-staging.png). Using the repository viewport helper removed a repeated screenshot strip on macOS.

## Additional regression sweep

Exit codes during development for apps/maple-web/tests/*.mjs Studio scenarios follow. The expanded project workflow, ecosystem and Harness were checked again after consolidating each lab environment's databases.

```text
0 studio-projects
0 studio-ecosystem
0 studio-context-actions
0 studio-navigation
0 studio-operations
0 studio-directory
0 studio-harness-workspace
0 studio-managed-agents
0 studio-agent-builder
0 studio-playground
0 studio-component-actions
0 studio-shell-actions
0 studio-feature-actions
0 studio-control-actions
0 studio-workbench-actions
0 studio-workbench
0 studio-routes
0 studio-capabilities
0 studio-identity
0 studio-build-agents
0 studio-harness
```
