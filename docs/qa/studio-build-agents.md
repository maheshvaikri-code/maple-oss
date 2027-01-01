# Build Agents · Local verification

[Operator guide](../studio-build-agents.md) · [Code review](../reviews/studio-build-agents.md) · [Security](studio-build-agents-security.md) · [Independent QA](studio-build-agents-independent.md)

Tested with Chrome, the repository Playwright and disposable PostgreSQL fixtures. Run each named suite with node under apps/maple-web/tests. Python selection used tests/test_studio_ecosystem.py and tests/test_studio_lab_controls.py. Selected output follows.

```text
studio-build-agents.mjs
Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow
management-studio.mjs
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
studio-shell-actions.mjs
Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.
studio-navigation.mjs
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
studio-component-actions.mjs
Studio component actions passed
13 passed in 0.36s
```

Before implementation the new test timed out waiting for Reload draft. The broader registry test subsequently caught paused lease polling. Registry reordering now preserves focused inputs and assignment identity. Both manual refresh and Retry guard edits. A later successful poll clears the stale registry warning without resetting the name. The final exercise replaced an occupied slot, restored its previous agent, cleared the slot and checked the registry text remained identical. A separate signed-in Chrome trial opened directly to Agents.

Inspected light and dark layouts at 1280 and 1440, 390 mobile width and 200% CSS zoom. No screen reader, native browser zoom, production rollout, online audit or full repository suite. These results cover the local Studio change.
