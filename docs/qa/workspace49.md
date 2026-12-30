# Phase 49 qualification · 30 December 2026

Local synthetic preview on feat/workspace-enterprise. Base fea7e6c8. Final implementation 8bb8d9df. See [scope](../briefs/workspace49.md), [code review](../reviews/workspace49.md), [independent QA](workspace49-independent.md) and [security](workspace49-security.md).

## Integrated runs

The Python checks used unprivileged socket-only PostgreSQL clusters. The application lanes used the repository's Playwright with local Chrome, two gateway processes, real saved state and no Qwen. These commands run the dedicated checks on a workstation with the [documented prerequisites](../workspace-enterprise.md), installed browser test dependencies and Chrome.

```sh
python -m pytest -o addopts= -q tests/test_workspace_identity.py tests/test_workspace_agents.py tests/test_workspace_enterprise.py
node apps/maple-web/tests/workspace-enterprise.mjs
node apps/maple-web/tests/workspace-team.mjs
node apps/maple-web/tests/workspace.mjs
node apps/maple-web/tests/management-studio.mjs
```

The last line below is the broader focused run of tests/test_workspace*.py, tests/test_management_studio.py and tests/test_gate_workflows.py with MAPLE_TEST_POSTGRES enabled on a disposable cluster.

```text
26 passed in 4.37s
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
187 passed in 8.24s
```

The UI run used MAPLE_WORKSPACE_SHOTS and a local axe-core script via MAPLE_AXE_PATH. The [author](workspace49.png) and [budget](workspace49-budget.png) screens passed the configured WCAG A/AA scans in both themes at 1440, 1280, 640 and 360 CSS pixels. I inspected captures, exercised keyboard submission, reduced motion and 200% CSS zoom at 1280. This is partial accessibility evidence. No screen reader session or formal conformance audit took place.

## Supplemental local drills

A temporary test harness intercepted only the browser authorization redirect with a synthetic account. A loopback HTTPS provider checked the proof key and returned a signed ID token over a certificate-verified connection. Chrome verified the account, sanitized callback URL, empty session storage and successful revocation. No external identity service was used.

With an instrumented loopback MCP inventory fixture, hold the first read while another gateway checks activity, retries the same request and attempts to save a policy. Both writes return 409. Release the read and replay the committed request. Withdraw the allowed tool and check for 503 without another invocation. Set the per-agent ceiling and total estimate ceiling independently below the next reservation, verify 429 in each case and then restore room for the run.

```text
Chrome synthetic redirect, TLS token exchange, PKCE, signed identity, callback cleanup and logout passed.
MCP passed: active researcher visible, overlapping retry and budget change blocked, 1 call across 2 gateways, revoked tool denied.
Budget passed: independent token and cost refusals, successful run after policy revision 4.
```

## Regression history

The early full Python run began before the last review corrections. A separate existing browser test caught the Studio manual refresh regression. The failing output before the corresponding fixes included

```text
Team verification failed at studio
E   assert 200 in (403,)
E   Failed: key mode opened OIDC data
```

The browser review also identified stale edits, a lost attachment and a duplicated conversation on uncertain delivery. The integrated checks above include regressions for those paths. No failing expectation was removed. The first broad Python result was

```text
7110 passed, 7 skipped, 5 subtests passed in 386.40s (0:06:26)
```

## Local checks

Black, isort, flake8, mypy and Bandit ran on the Python diff. Additional repository checks at 7f78bd2e returned

```text
26 design references verified
All 239 files have proper license headers
README has all 5 required sections
Secret scan clean across 12 commit(s).
11 files would be left unchanged.
0
Success: no issues found in 11 source files
```

Hosted CI and current online dependency advisories remain unverified. No production approval, publication or deployment is implied.
