# Managed agents · Local qualification

31 December 2026 · Baseline c681ef1e. [Brief](../briefs/studio-managed-agents.md) · [Scope](../adr/273-studio-managed-agents.md) · [Guide](../studio-managed-agents.md) · [Review](../reviews/studio-managed-agents.md) · [Independent QA](studio-managed-agents-independent.md) · [Security](studio-managed-agents-security.md)

## Method

Used Python 3.12, temporary PostgreSQL and loopback NATS. The server selection was `python -m pytest -o addopts= -q -rs tests/test_management_studio.py tests/test_studio_*.py` with the local fixtures enabled. The two new HTTP tests failed before integration. The authenticated path now exercises role, scope, quota, revision, origin, duplicate commands and approval replay. No pre-existing tests were changed.

Run `node apps/maple-web/tests/studio-managed-agents.mjs` with the [lab prerequisites](../studio-ecosystem.md#start-a-private-exercise). Set MAPLE_FLEET_SHOTS to a private directory to keep captures. Tested both themes at 1440 and 1280, 390 px width, 200% CSS zoom and reduced motion. Inspected the editor, reviewer and running release. A first browser test matched the refresh response instead of the write. The assertion now waits for a command response. The navigation regression failed on `assert.ok(prompted)` before the guard. The final run exercised both cancellation of discard and a delayed response after a write. The legacy draft, navigation and shell suites were also rerun.

## Selected output

```text
656 passed in 25.22s
studio-managed-agents.mjs
Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow
studio-build-agents.mjs
Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow
studio-navigation.mjs
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
studio-shell-actions.mjs
Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.
management-studio.mjs
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
studio-feature-actions.mjs
Studio feature controls passed · cancellation, three toggles, stale and lost responses, rediscovery, scope, roles and reflow
studio-component-actions.mjs
Studio component actions passed
studio-ecosystem.mjs
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
```

A separate three-version drill exercised the real local Fleet with the access fixture. After each refusal it compared author-visible state against the prior author snapshot. It requested two release replicas, attempted three, sent four requests, then disabled staging, rolled back and checked stopped-state recovery.

```text
Version 1 rejected failed test, rejected unapproved promotion, fenced replay and overscale, replicas [1, 2, 1, 2]
Version 2 rejected failed test, rejected unapproved promotion, fenced replay and overscale, replicas [1, 2, 1, 2]
Version 3 rejected failed test, rejected unapproved promotion, fenced replay and overscale, replicas [1, 2, 1, 2]
Staging disabled, recovered v2, stopped both slots, archived and restored stopped agent
```

Black, isort, Flake8, mypy and Bandit were run on the relevant Python files. Mypy reported `Success: no issues found in 8 source files`. Existing pytest asyncio deprecation warning observed. Coverage excludes the full repository suite, a current Python advisory scan, native assistive technology, independent host failure, remote providers and production deployment. Reviewer separation uses different lab credentials. The local operator can access both. The deterministic input filter is intended for synthetic examples only.
