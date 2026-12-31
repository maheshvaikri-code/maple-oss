# Web Fleet qualification · 30 December 2026

**Local preview only. Firefox qualification is open.** The implementation through `6fe55a54` covers the approved synthetic profile. [Scope review](../reviews/web-enterprise-scope.md) maps each phase to its tests. [Code review](../reviews/web-enterprise.md), [security review](web-enterprise-security.md) and [independent QA](web-enterprise-independent.md) include the initial failures and verification of the fixes.

## Reproduce

Use the [lab prerequisites](../../apps/maple-web/FLEET.md), Python test packages and Bot as in [Applications](../../.github/workflows/applications.yml). Install Chrome and the repository's Playwright browsers. Keep port 4173 free. Use a trusted private checkout. The full gate requires all three engines.

```sh
(cd apps/maple-web && npm ci --ignore-scripts && ./node_modules/.bin/playwright install chromium firefox webkit)
bash tools/check_web_runtime.sh
```

## Local evidence

Ran the repository Python suite against a temporary PostgreSQL socket and local NATS with the harness drill enabled. The seven skips came from conditional broker checks and missing optional protobuf. The Web tests have separate discovery. Counts below should not be added together.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7317 passed, 7 skipped, 5 subtests passed in 450.38s (0:07:30)
```

The gate self-tests, Web Node tests, workflow parity, existing browser and design suites and isolated Python and Chrome checks ran as separate commands. Selected output follows.

```text
4 passed in 0.04s
✔ invalid responses and revocation fail closed without echoing secrets (0.368708ms)
✔ invalid dimensions and coefficients fail before adapter access (2.951375ms)
ℹ tests 111
ℹ pass 111
ℹ fail 0
ℹ skipped 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
120 passed, 101 subtests passed in 7.72s
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
Chrome automatic backend webgpu WebGPU parity true
regressionV1 21 of 24 correct both engines matched
heldOutV2 17 of 18 correct both engines matched
Chrome passed local model, abstention, cancellation, worker CSP and no network calls beyond local assets.
Observe passed: Core trace correlation, no-match, cancellation, timeout, failure, clear during run, reload, summary, WASM, review, keyboard, 320px and local-only requests.
Outbox Chrome passed: validation, isolation, replay, concurrent tabs, capacity, tamper rejection
Browser supervisor passed: fixture inference 3 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
Enterprise Chrome passed: browser download, signing, two producers, replay, two tenant sessions, synthetic metering, regression alert, close and isolation.
TLS checks passed: exact hosts, origin, MIME, MCP session order, peer replay refusal and protected stream.
Local HTTPS passed: three origins, consent and denial, signed peer, real MCP session, mobile width, reset.
Modified client rejected before service start.
Qualified local HTTPS manifest SHA-256 b6a97b11543f48e2508717587a2d426258ccddecbb40f647567575e1fbeff9da Qwen disabled
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
Chrome actions passed: trusted confirmation, stale and changed data, navigation, expiry, document replacement, gateway guard, denied, verified, ambiguous result, no resubmission.
supplier-observe light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
widget light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
platform light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
enterprise light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
network light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
live light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
popup light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
```

Strict TypeScript checking included valid reruns and the rejected partial input type. Built the private tarball, imported the Fleet export and compiled the guide example in an empty local consumer. Checked interactive startup and normal exit in a private terminal. No codes are retained here. Black, isort, flake8, mypy and Bandit at medium severity or higher ran against the changed Python files.

```text
Fleet SDK import: function
found 0 vulnerabilities
13 files would be left unchanged.
0
Success: no issues found in 13 source files
```

## Browser gate

The three-engine comparison completed Chrome before the pinned Playwright Firefox launch timed out on macOS. WebKit comparison ran separately. A separate driver exercised the same Fleet browser test with Chrome and WebKit. Captured output from those checks includes

```text
chromium passed comparison, keyboard, restore, IndexedDB and WASM
browserType.launch: Timeout 180000ms exceeded.
chromium fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
webkit fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
```

Firefox failed before navigation. Diagnostics included a denied macOS sandbox extension and a framebuffer error. No cause was established. The pinned browser and required checks remain in place. Run both comparison and Fleet through the complete launcher on an authorized compatible host before release.

Reviewed Fleet screenshots of the empty queue, pending review, completed run, branch and operator states. Checks included light and dark palettes, keyboard interaction, reduced motion, 1280, 1440, 640 and 375 CSS pixel widths and 200% CSS zoom. The lab exercised loss of a decision acknowledgement and loss of the subsequent refresh. CSS zoom and automated checks do not establish assistive technology conformance or physical mobile usability.

No hosted CI, public deployment, external identity provider, live model, remote hosts or production effects were involved. The inference figures above are fixture results. Functional evaluations test policy outcomes. Token values are simulated.
