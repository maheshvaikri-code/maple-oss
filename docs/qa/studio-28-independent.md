# Independent QA for Studio 28

**Focused QA verdict — PASS** for ccc40b1..da1050c on macOS, Python 3.12.16 and the repository Playwright with Chrome, 27 December 2026. Local disposable fixtures only. Full regression and security sign-off are separate.

## Execution evidence

The initial focused run skipped two local PostgreSQL tests. Enabling the disposable PostgreSQL lab exercised all 26 checks at da1050c. Pytest warned that asyncio_default_fixture_loop_scope is unset. Both Chrome suites ran on the same candidate with MAPLE_STUDIO_SHOTS set for governance.

```text
$ python -m tools.design_references
26 design references verified
$ MAPLE_TEST_POSTGRES=1 python -m pytest --no-cov -q tests/test_management_studio.py tests/test_studio_{distributed_connect,extensions,review,campaign,history}.py
============================== 26 passed in 2.56s ==============================
$ cd apps/maple-web
$ node tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
$ node tests/studio-workbench.mjs
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

## Acceptance and edge cases

| Area | Executed checks and results |
| --- | --- |
| Registries | Host filtering excluded unsafe names and private metadata. Handlers stayed idle. Search and selection reached review readiness. 129 skills returned 128 plus truncation. |
| Distributed | Peer state changed after disable and revocation. No alias, destination or handler invocation surfaced. Wrong scope and malformed requests left the fixture unchanged. Four concurrent rotations produced one success. Author cancellation, disable, enable, rotate, revoke and replay checks passed. Reviewer writes returned 403. Missing opt-in and revoked author access also returned 403 without invoking the lab change callback. |
| Timeline | Exact workflow and UUID matched one Observe record, excluding other runs and workflows. The missing UUID returned null. A mismatched workspace returned no run and made no ledger calls. The failed evaluation and successful Observe event appeared together. The fixture recheck covered idle polling, repeated idle failure and timeout propagation. |
| Routes and Builder | Checked duplicate and empty values, keyboard add/remove/undo, conditional and fork/join payloads, delayed stale response, interrupted validation and retry. Builder review was disabled initially and after editing a validated step. Escape returned focus to Prepare for review in both editors. |
| Proposal | Verified downloaded SHA-256 and definition name. Editing the version removed the download action. Direct checks confirmed changes to scope, policy, version or exact definition bytes change the digest. Crossing 65,535/65,536/65,537 bytes with 62/63/64 version characters accepted exactly the four combinations within both limits. |
| Display | Inspected light and dark screenshots of five views at desktop and narrow widths. Chrome reported no document width overflow at 1440, 1280, 640 or 360 pixels. Reduced motion was enabled. |

An isolated Chrome probe rejected the first registry and connector requests, pressed Enter on retry and returned null. The displayed messages were

```text
distributed No distributed manager configured for this workspace.
extensions No extension registries configured. Ask the workspace host to bind them.
```

## Zoom and keyboard regression resolved

At 298580f, tabbing twice from Download proposal at 1280 × 720 with 200% CSS zoom placed the focused Prepare proposal button below the viewport. Its bottom measured 843.21875 px. The dialog fix in 91defbc and its regression test passed at da1050c. The test asserts focus and both vertical bounds in both themes, including 1280 × 720 at 200% CSS zoom and the equivalent 640 × 360 layout. Screenshot inspection confirmed the complete button and focus ring were visible. Native browser zoom and a screen reader were not independently exercised.
