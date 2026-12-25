# Web Networks qualification · 25 December 2026

[Plan](../plans/web-networks.md) · [Operator guide](../../apps/maple-web/NETWORKS.md) · [Review](../reviews/web-networks.md)

## Scope and history

On feat/maple-web, 4148512 froze private contracts. 21a5362 implements bounded graphs. f146cde adds model and MCP adapters. 3c9dd6f builds and verifies loopback sites. b88b80e provides supervisor and peer delegation. 2564591 integrates the desk, cards, trace, SDK and browser tests. 75ea4b5 fixes Unicode limits. 0ca7238 ignores generated private keys. 45c5466 documents usage. 5991b31 includes that guide in the SDK archive.

The first CLI unit run used temporary fixtures while assets were developed. All integrated runs below used real compiled assets. The first optional Qwen browser run failed with a generic handler error. The local model included an empty reasoning wrapper. The host test bridge removes only an empty prefix before the strict single-word classification check. The default site never calls the model endpoint.

Boundary failures reproduced before correction

```text
✖ mock responses fit the runtime UTF-16 limit without splitting a code point
  Error: Invalid handler result
  AssertionError [ERR_ASSERTION]: NETWORKS.md
```

## Clean archive

At 45c5466 used macOS, Node 24.24.0, Python 3.12.16 and Chrome. The first initdb command encountered a previous temporary directory. Created a fresh disposable PostgreSQL cluster using a private Unix socket without replacing earlier data. Ran npm ci offline, npm test, Web unittest discovery with MAPLE_TEST_WEB_PG=1, networks with fixtures and again with MAPLE_TEST_NETWORK_QWEN=1, Core parsing of every exported event, inference, browser, outbox, connected, extension, observe, enterprise, platform_trial.py with MAPLE_PLATFORM_TRIAL=1 and pytest tests/observe. Existing pytest-asyncio fixture scope warning. Excerpts

```text
ℹ tests 90
ℹ suites 0
ℹ pass 90
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1189.940792
----------------------------------------------------------------------
Ran 93 tests in 1.418s

OK
Browser supervisor passed: fixture inference 3 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
Browser supervisor passed: host-bridged local Qwen 49 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
4 v1 Observe events verified [('policy', 'ok'), ('route', 'ok'), ('draft', 'ok'), ('support-desk', 'ok')]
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
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
============================= 104 passed in 5.75s ==============================
waiting for server to shut down.... done
server stopped
```

Host-bridged Qwen used only the approved local qwen3-8b model and fixed synthetic classification. The standalone provider probe reported 44 input and 5 output tokens. The peer used temporary in-memory Ed25519 keys and the tool used a JSON-RPC double. The browser test checked exact method order, two approvals, inert display and expected result. No partner traffic, API keys, external providers or deployment.

## Final private handoff

At 5991b31 repeated npm test and node tests/networks.mjs. Independently installed the packed SDK offline into a fresh directory and ran the documented greeting with the package subpath. Ran the signed CLI walkthrough, extracted the ZIP separately and verified it with the separately held public key. Exercised all three preset tickets and the example policy check on the running preview. The local audit used offline data. git diff --check was clean.

```text
✔ agrees with scalar multiplication at maximum shape (0.396083ms)
ℹ tests 90
ℹ suites 0
ℹ pass 90
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1207.271291
Browser supervisor passed: fixture inference 3 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
hello started
hello completed
Hello MAPLE
Valid network
Verified Ed25519 signature and integrity
Verified Ed25519 signature and integrity
Billing verified
Access verified
Delivery verified
Sensitive example sent to manual review
found 0 vulnerabilities
```

Private handoff SHA-256 values for this build only. The signing key was generated outside the checkout. The bundle contains no key material.

```text
d5b67a937001e981081eb12109c86615591f4b57ca9e6ab9038a91306fc4097e  public.pem
0da50e526b0659ed92ca15c300ed7b888e04f0e45eab6b574cc2a3537d1343f6  maple-support-desk.zip
a5f7a8477f253427d370d9a3d515d2038b9eff77bfa4fde31dd53221c8c6f615  maple-web-0.2.0-dev.0.tgz
```

The private SDK and CLI use Node and TypeScript. No Python CLI installation, public package, third-party network format compatibility, live federation, arbitrary tool execution, background persistence, production throughput or 24-hour soak is claimed. Stop the local listener to roll back. Existing Core, paired sites and extension permissions are unchanged.
