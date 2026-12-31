# MAPLE Web readiness review

Reviewed local revision `b4ad9df8` on 2026-12-30. Scope covers the browser runtime, private SDK, paired services and synthetic examples under [apps/maple-web](../../apps/maple-web/README.md). No live model, partner, customer data, production infrastructure or remote hosts were involved. This is a capability assessment, not release authorization.

**Decision** — ready for controlled local demonstrations and trusted integration development. A hosted, multi-tenant deployment needs additional engineering and qualification. The tested profiles have different trust and durability boundaries.

## Priorities

| Priority | Evidence | Acceptance before expanding use |
| --- | --- | --- |
| P0 · Regression coverage | [Default pytest discovery](../../pyproject.toml#L144) selects tests/. [Application checks](../../tools/check_applications.sh#L9) include Node units, parity, the comparison and design checks. Browser-specific Python tests and several standalone Chrome scenarios fall outside that gate. | Run the Web Python directory with disposable PostgreSQL enabled. Require the portal trial, inference, Observe, outbox, networks, connected Bot, enterprise collector, extension and isolated HTTPS checks. Fail on missing required cases. Keep live models optional. |
| P0 · Hosted access | The [paired SDK](../../apps/maple-web/src/sdk.ts#L67) requires HTTP on 127.0.0.1. [Portal grants](../../apps/maple-web/web_sessions.py#L58) are in memory with reader and submitter roles and a maximum 900-second lifetime. The [HTTPS lab](../../apps/maple-web/NETWORKS.md) demonstrates a separate trust domain. [Operations identity exchange](../../apps/maple-web/RESILIENCE.md) does not sign users into this portal. | Keep loopback restrictions. Define a separate hosted gateway with authenticated tenant binding, federated login, authorization per operation, session revocation across replicas, quotas and audited access. Verify isolation and failover before exposing it. |
| P0 · Workflow continuity | [Outbox jobs](../../apps/maple-web/src/outbox.ts#L1) support summary and compare. [Network execution](../../apps/maple-web/src/network.ts#L161) is bounded and in memory. The browser trial recovers submitted jobs. It does not recover a general graph midway. | Register versioned trusted graphs with Core. Persist step receipts, approval decisions and checkpoints. Demonstrate restart after each boundary, duplicate suppression and refusal to retry uncertain effects. Add inspection through [WorkflowTimeline](../workflow-time-travel.md) for eligible simulations only. |
| P1 · Operations and policy | Signed metrics, evaluations and tenant dashboards work. The [SDK host](../../apps/maple-web/NETWORKS.md#L114) supplies transport policy and provider spending controls. Tool reads and peer approval use limited profiles. | Correlate browser, Core, Observe and Studio run IDs. Exercise host guardrails, pre-call spend enforcement, approval expiry and denied connector access end to end. Keep secrets server-side. |
| P1 · Browser support and distribution | [SDK packaging](../../apps/maple-web/pack-sdk.mjs#L27) is private. Tested browsers were Chrome and Chromium. Browser labels and the synthetic English classifier are limited in scope. | Define a supported browser matrix, run Firefox and WebKit on applicable surfaces, test real mobile and assistive technology, document storage eviction and upgrade recovery, and verify signed rollback. Preserve the extension's exact-page restriction. |

## Verification

Node 24.24.0 and repository Playwright 1.61.1. Ran npm test, workflow parity, browser, design-web, inference, observe, outbox, networks, connected, enterprise, live and extension scripts from the Web directory. The extension used temporary Chromium with the demo on 127.0.0.1 port 4173. The portal requires the [Python trial launcher](../../apps/maple-web/PLATFORM.md#L102) to issue sessions on stdin. Direct Node invocation without that input failed. The complete launcher passed using fresh roles on a disposable PostgreSQL socket. Python tests first skipped two PostgreSQL cases. Enabling MAPLE_TEST_WEB_PG on a disposable database ran both.

Selected command output

```text
ℹ tests 105
ℹ suites 0
ℹ pass 105
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
94 passed, 101 subtests passed in 1.22s
✔ reject migration drift even for SDK-valid networks (1.426334ms)
✔ a failed synthetic branch prevents the SDK join (0.662416ms)
✔ Core and Web SDK runs honor the same dependency barriers (120.607584ms)
ℹ tests 3
ℹ suites 0
ℹ pass 3
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 124.916917
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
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
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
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

All 26 pinned design references verified. Inspected representative light and dark desktop, mobile-width and zoom captures across seven surfaces. No obvious blocking overlap in the reviewed views. MAPLE Web still uses navy and teal on these surfaces. Studio and Workspace have a separate charcoal and red-orange palette under [DESIGN.md](../../DESIGN.md). The automated checks do not establish full accessibility compliance. The two inference fixtures demonstrate backend agreement and include classification errors. They do not qualify a customer model.
