# MAPLE Web · offline extension action qualification

24 December 2026 · [Brief](../briefs/web-actions.md) · [Decision](../adr/195-offline-action.md) · [Operator instructions](../../apps/maple-web/README.md#change-the-limits-once)

## Build and work history

- `dc7f8c4` recorded owner approval and the single-action boundary. `2b503f2` added the policy. `93eb402` supplied comparison markers only in offline mode.
- `49e6557` passed the initial 55 Node tests, 28 Python tests and Chromium checks. Independent review found that the destination could accept a late operation after wall-clock skew. The new deterministic test failed before the fix with the following diff.

```text
  +   35000
  -   30000
```

- `6b2facc` preserved the preview's absolute monotonic cutoff, rechecked it after tab lookup and cancelled pending dispatch on teardown. Tests cover the original reproducer, a late tab lookup and a simulated popup pagehide before injection.
- Extracted a clean Git archive of this revision. Node v24.24.0, Python 3.12.16, PostgreSQL 17.12. Installed locked packages offline with scripts disabled. The first database run rejected the lab socket directory (0755) with `maple.durable.db.DurableError: UNSAFE_SOCKET` and `FAILED (errors=2)`. Changed only this temporary directory to 0700 and repeated the suite. PostgreSQL listened only on its private Unix socket and stopped after testing. The local demo served the same app build throughout. No remote jobs.
- From apps/maple-web ran npm test (including TypeScript builds), Python unittest discovery under tests with MAPLE_TEST_WEB_PG=1 and the private database, then node tests/inference.mjs, browser.mjs, outbox.mjs, connected.mjs and extension.mjs from that test directory. Prettier checked the extension implementation and action harness. npm audit used the offline cache, so advisories may be stale.

## Final output excerpts

```text
ℹ tests 56
ℹ suites 0
ℹ pass 56
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 338.897125
............................
----------------------------------------------------------------------
Ran 28 tests in 0.376s

OK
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
waiting for server to shut down.... done
server stopped
Checking formatting...
All matched files use Prettier code style!
found 0 vulnerabilities
```

## Acceptance and limitations

Playwright used a temporary Chromium profile with the real unpacked extension, a toolbar grant and a separate extension tab for packaged popup controls. The native toolbar popup's visual layout and screen-reader experience remain unverified. Only the exact trusted loopback demo was in scope. No production, hostile-page, multi-host or soak qualification.

The action test verified a change from $5,000 and 7 days to $4,500.25 and 12 days. Apex Industrial won, the run changed, three workers started and supplier inputs and storage stayed unchanged. The harness then dropped the response to a second confirmed comparison. The page reported no match, the receipt reported unknown and total worker starts stayed at six. Receipts contain exactly id, outcome, at and digest. Their checksum is unsigned.

The working extension matched the clean build byte for byte. The local development ZIP includes LICENSE and NOTICE. No publication or tag. To roll back, unload the extension and reload the offline sample without saving changes.

```text
No errors detected in compressed data of dist/maple-web-local-0.2.0.zip.
8847dcee46b7730c6264d88d821a3937ff6d66d511c5ff4fd36a99bbe45d56f4  dist/maple-web-local-0.2.0.zip
```
