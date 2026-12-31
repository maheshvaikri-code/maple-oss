# Workspace navigation qualification

December 31, 2026 · local synthetic workspace. [Navigation guide](../management-studio.md#navigate-by-task) · [Code review](../reviews/studio-navigation.md) · [Independent QA](studio-navigation-independent.md) · [Security](studio-navigation-security.md).

The initial Studio test run passed 612 tests and skipped three. The PostgreSQL-enabled run below used the same selection with disposable local fixtures. Existing Chrome suites exercised workspace sessions, separate directory administration, managed accounts and approval controls. The focused navigation test walked both roles, checked missing registration behavior, tested a policy submission and verified active-agent filtering. It used reduced motion and checked layout at 1440, 1280, 640 and 390 pixels plus 200% CSS zoom. The checks establish navigation coverage. They do not qualify external providers or screen-reader behavior.

## Local commands

Use the [local lab environment](../studio-ecosystem.md#start-a-private-exercise) and repository Playwright. Run the Python tests with the disposable PostgreSQL fixture described in [ecosystem qualification](unification.md#reproduction).

```sh
python -m pytest -o addopts= -q -rs tests/test_management_studio.py tests/test_studio_*.py
node apps/maple-web/tests/studio-navigation.mjs
node apps/maple-web/tests/management-studio.mjs
node apps/maple-web/tests/studio-ecosystem.mjs
node apps/maple-web/tests/studio-directory.mjs --native
```

## Selected output

```text
615 passed in 26.74s
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
```
