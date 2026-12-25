# Local HTTPS policy desk qualification · 25 December 2026

[Private plan](../plans/web-live.md) · [Review](../reviews/web-live.md) · [Run the desk](../../apps/maple-web/NETWORKS.md#private-https-policy-desk)

## History

On feat/maple-web, f458ac8 defined the private lab. 8528579, 4480148 and 2b6255e added forms, streaming and HTTPS channels in parallel. 3f11b61 integrated the CLI, SDK, local servers, browser UI and candidate verifier. The first exact-label browser check timed out. Explicit label association fixed keyboard access. 64bde50 isolated model requests from proxies. 265d95f and 77d2030 closed the two review findings. 6e59ece completed operator documentation.

## Reproduction and results

Clean git archive of 6e59ece, Node 24.24.0, Python 3.12.16, Chrome, disposable PostgreSQL on a private Unix socket. Offline npm ci with scripts disabled, npm test including TypeScript compilation, Python unittest discovery with MAPLE_TEST_WEB_PG=1, Chrome live, networks, inference, browser, outbox, connected, extension, observe, enterprise and Python platform_trial with isolated roles, then pytest on tests/observe. The existing pytest-asyncio fixture loop scope warning appeared. All ten browser commands completed and the database stopped.

Selected output from the clean run

```text
ℹ tests 105
ℹ suites 0
ℹ pass 105
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1232.3715
Ran 93 tests in 1.494s
OK
TLS checks passed: exact hosts, origin, MIME, MCP session order, peer replay refusal and protected stream.
Local HTTPS passed: three origins, consent and denial, signed peer, real MCP session, mobile width, reset.
Qualified local HTTPS manifest SHA-256 355e22d1605371fdd7f3ec3456fe57563ac05572c2d15baefcecde2519aa9385 Qwen disabled
Browser supervisor passed: fixture inference 3 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
Chrome automatic backend webgpu WebGPU parity true
regressionV1 21 of 24 correct both engines matched
heldOutV2 17 of 18 correct both engines matched
Chrome passed local model, abstention, cancellation, worker CSP and no network calls beyond local assets.
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Outbox Chrome passed: validation, isolation, replay, concurrent tabs, capacity, tamper rejection
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
Chrome actions passed: trusted confirmation, stale and changed data, navigation, expiry, document replacement, gateway guard, denied, verified, ambiguous result, no resubmission.
Observe passed: Core trace correlation, no-match, cancellation, timeout, failure, clear during run, reload, summary, WASM, review, keyboard, 320px and local-only requests.
Enterprise Chrome passed: browser download, signing, two producers, replay, two tenant sessions, synthetic metering, regression alert, close and isolation.
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
============================= 104 passed in 5.91s ==============================
server stopped
```

## Signed delivery

The private local output directory is apps/maple-web/dist/live-preview-6e59ece. The site was built with a fresh external signing key. Verified this site and the earlier 5991b31 static site separately. Extracted the new ZIP into a fresh directory and ran tests/live.mjs with --public, MAPLE_TEST_NETWORK_QWEN=1 and an unreachable environment HTTP proxy. The tamper probe modifies only a temporary verified copy. Separate Access run with Chrome waited for visible partial text, clicked Cancel and monitored Node http.client.request.start for the upstream error and close. External SDK consumer imported the tarball entry outside the repo. Prettier checked changed JS, TS, HTML and CSS. The dependency check was offline and provides no current advisory coverage.

```text
TLS checks passed: exact hosts, origin, MIME, MCP session order, peer replay refusal and protected stream.
Live Qwen stream completed Qwen 8B · 107 total tokens
Interrupted and cancelled drafts cleared.
Local HTTPS passed: three origins, consent and denial, signed peer, real MCP session, mobile width, reset.
Modified client rejected before service start.
Qualified local HTTPS manifest SHA-256 355e22d1605371fdd7f3ec3456fe57563ac05572c2d15baefcecde2519aa9385 Qwen exercised
Real partial Qwen response cleared. Upstream HTTP request closed with ABORT_ERR
4481fe74d3c424eb6806d52a16842c983419c759b691e202d18d112be1a271ca  public.pem
d33970c7ff9158413847a577cea6ce6fa24c577326f115fb72a892b3933fd86a  maple-policy-desk.zip
eff59066b12685dc82d98442fa98725e1624ede2955e4d1c19fb56edce0a87b9  maple-web-0.2.0-dev.0.tgz
Packed SDK exposes all five connected exports.
All matched files use Prettier code style!
found 0 vulnerabilities
```

The Qwen result establishes stream interoperability and reported token arithmetic. Response quality, exact model weights, retention and internal compute shutdown were outside the test. Public deployment, partner systems, hosted CI, production credentials and a 24-hour soak were excluded. Close the disposable browser or stop the launcher to end this trial. The offline desk remains available separately.
