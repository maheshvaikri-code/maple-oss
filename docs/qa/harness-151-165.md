# Agent Harness qualification · 151–165

Local macOS, private disposable PostgreSQL and NATS test services, SQLite journals, loopback MCP and Chrome. No remote trial, persistent service, live provider or full repository run. The two browser identities model role separation within one trusted operator account.

## Python

Run with the repository's PostgreSQL, NATS and Harness drill fixtures enabled.

```sh
python -m pytest -o addopts= -q -rs tests/agent_harness tests/test_management_studio.py tests/test_studio_*.py
```

```text
850 passed in 27.42s
All done! ✨ 🍰 ✨
10 files would be left unchanged.
Success: no issues found in 10 source files
All 261 files have proper license headers
README has all 5 required sections
26 design references verified
```

Changed Python files passed Black, isort, scoped Flake8 and mypy with explicit package bases and silent imported modules. The example in the [guide](../harness-workspace.md) reached review. The quota fault case injects a failure after claim and verifies that a retry neither dispatches nor charges again. A second regression mutates a nested price and replaces a supplier immediately before persistence. Before correction it produced the following failure.

```text
E       assert [-10, 5] == [600, 5]
```

## Chrome

Run each script with Node from the repository root. The new workspace test exercises both authenticated ports, reduced motion, keyboard operation, light and dark, 1280 and 1440 desktop widths, narrow layout and 200% CSS zoom. Inspected [release](harness-released-light.png), [review](harness-review-dark.png), narrow and enlarged screenshots. CSS zoom does not qualify native browser zoom or screen-reader behavior.

```text
apps/maple-web/tests/studio-agent-builder.mjs
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
apps/maple-web/tests/studio-component-actions.mjs
Studio component actions passed
apps/maple-web/tests/studio-ecosystem.mjs
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
apps/maple-web/tests/studio-harness.mjs
Agent Harness passed · all three offline exercises, eight-receipt limit, goal reuse, lost reply, quota, withheld output, reviewer isolation, keyboard, themes, zoom and reflow
apps/maple-web/tests/studio-managed-agents.mjs
Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow
apps/maple-web/tests/studio-navigation.mjs
Studio navigation passed: keyboard, themes, reflow and role boundaries
apps/maple-web/tests/studio-playground.mjs
Playground passed · version comparison, temporary bindings, suite, UTF-8, work accounting, stale revision, lost receipt, history, reviewer isolation, themes, zoom and mobile
apps/maple-web/tests/studio-harness-workspace.mjs
Harness workspace passed · definition, checkpoint, resume, automatic steps, separate approval, artifacts, branching, denial, cancellation, tool permission, citation repair, custom quotes, conflict recovery, themes, reflow
```

The first recovery test timed out while pressing a disabled button after refresh. The final test waits for the refreshed controls. Both injected HTTP 409 and 503 produce a single command, keyboard focus on the error and a preserved draft. Manual submission after refresh succeeds.
