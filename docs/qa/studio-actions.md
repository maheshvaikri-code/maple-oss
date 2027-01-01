# Studio task verification

31 December 2026 · Local qualification from `6e4b2eb6` through `254fb156`. [Operator guide](../studio-actions.md) · [Light](studio-actions-light.png) · [Dark](studio-actions-dark.png) · [Review](../reviews/studio-actions.md) · [Security](studio-actions-security.md) · [Independent QA](studio-actions-independent.md)

## Method

Used disposable PostgreSQL and loopback NATS with `python -m pytest -o addopts= -q -rs tests/test_management_studio.py tests/test_studio_*.py`. For browser verification run each suite below as `node apps/maple-web/tests/<suite>.mjs` with the [local prerequisites](../studio-ecosystem.md#start-a-private-exercise), Chrome and Playwright. Run studio-directory with `--native`.

studio-navigation, studio-shell-actions, studio-component-actions, studio-context-actions, studio-workbench-actions, studio-feature-actions, studio-control-actions, studio-ecosystem, management-studio, studio-identity, studio-workbench, studio-directory

## Observed output

```text
622 passed in 31.09s
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.
Studio component actions passed
Studio context passed · 10 destinations, scoped checks, retry, themes and reflow
Workbench actions passed for queues, revisions, runtime, credentials, targets, installation, traces and recovery.
Studio feature controls passed · cancellation, three toggles, stale and lost responses, rediscovery, scope, roles and reflow
Studio lab control actions passed
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
10 groups and 59 guide entries match the sidebar in order
```

## Regression and coverage

The shell check failed on the redundant page bar before removal. A quick second sidebar selection during an update also exposed a dropped navigation request. The shell test now exercises both. After independent review the Secrets regression delivered a successful server revocation, aborted the response and checked for any old credential panel. Before the fix the panel count failed with `1 !== 0`. Workbench actions, Workbench and Studio 29 were rerun after clearing both focused connector panels at mutation start. Refresh returned the missing binding.

Checked light and dark captures at desktop and mobile widths, reduced motion, keyboard behavior and 200% CSS zoom. Independent QA observed a strip on some light captures and found no duplicated DOM navigation. The headed author trial reported 10 groups, 59 pages and zero shortcut bars. Routing coverage is exhaustive across both workspace roles. Action tests use selected scenarios, including stale state, unavailable sources, role refusals, interrupted responses and retry. No manual screen reader session, external systems, current online advisory scan, full repository test run or production rollout.
