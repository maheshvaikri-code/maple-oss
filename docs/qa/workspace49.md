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

## Gateway loss and capacity

The supplemental recovery drill held a real loopback MCP read open, stopped the owning disposable gateway process and checked the surviving gateway. It rejected overlapping work with 409 and showed no committed item. After the database lease expired, a retry performed another read. The gateway recorded one committed event, and a further replay reused that result. This test demonstrates why the permitted tool must be safe to read twice.

The capacity drill used one sequential client per tenant running concurrently. For each thread the client alternated gateways across eight turns. It verified 429 on a ninth turn and on a 51st thread, stopped both processes, reopened the database and checked all 100 threads and their seven earlier turns each. Timing includes the HTTP round trip and full state response on the same machine during regression testing. These measurements are a local observation, not a service objective or a sustained throughput claim.

```text
Interrupted gateway closed. Standby blocked concurrent work. Waiting for actual expiry.
Gateway loss recovery passed: 60.7s expiry, 2 read-only lookups, 1 committed result, replay reused result.
Two tenants, 50 threads x 8 runs each. Gateway round-trip median and p95 ms: [('red', 24.8, 33.8), ('blue', 24.9, 33.8)]
800 committed turns recovered after stopping both processes. Overflow refused for both tenants. 100 events per Studio projection.
```

## Final corrected build

Ran the complete Python suite again on implementation 8bb8d9df with PostgreSQL, NATS and the harness drill enabled, using fresh sockets and data directories. Only documentation and review artifacts changed subsequently. The installed NATS driver made two absent-driver tests inapplicable. Two transport cases do not claim policy enforcement. Three optional serialization checks required the unavailable protobuf package. No test expectation was removed or relaxed.

```text
$ python -m pytest -o addopts= -q -rs
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7110 passed, 7 skipped, 5 subtests passed in 399.54s (0:06:39)
```
