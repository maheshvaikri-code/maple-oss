# MAPLE Observe Enterprise · 25 December 2026

[Brief](../briefs/observe-enterprise.md) · [Operator guide](../../apps/maple-web/ENTERPRISE.md) · [Reviews](../reviews/observe-enterprise.md)

## Work history

- 604cb7d and 8e4466a fixed the controller scope and contracts. bb543c4 added strict browser conversion, scorecards and window tests. cc7aa29 connected private CLI collection and dashboard sessions. The initial lifetime test froze only the monotonic clock so the wall clock legitimately returned 9994 instead of 10000 milliseconds. The test now controls both clocks, preserves the exact expectation and exercises wall rollback.
- Added regressions after independent review. Before 2f33904 the authentication assertion raised `AssertionError: 0 != 4` and Chrome timed out waiting for a shorter-window option. Both passed after correction.
- Verified a clean archive of 2f33904 using Node 24.24.0, Python 3.12.16 and isolated PostgreSQL 17.12 on a private Unix socket. Ran locked offline installation, npm test, unittest discovery in apps/maple-web/tests with MAPLE_TEST_WEB_PG=1 and pytest on tests/observe. Browser runs covered inference, comparison, outbox, connected, extension, local Observe, Enterprise and the disposable platform workflow trial. Pytest emitted a deprecation warning for unset asyncio fixture loop scope.
- The Enterprise scenario downloaded an actual browser report and signed it separately for two disposable tenants. Each separate collect process inserted four events, then zero on replay. A second producer contributed six synthetic model calls. Three current calls cost 60,000 nanoUSD at the test rates. Chrome verified the displayed amount and P95 regression, changed windows, closed during refresh, recovered a shorter retained window and switched tenants without seeing the other tenant's model data. A shortened response expiry tested browser clearing. The server expiry test uses controlled clocks.
- The collector tests also verified atomic conflict rejection, unsigned input, private path and origin checks, read-only routes and wrong producer or tenant. Browser and Core contracts are unchanged.
- Black, Flake8, mypy, Prettier and diff checks passed. Existing dependencies only. No live vulnerability feed, external service, remote host, production deployment, vendor invoice, screen reader or sustained load was tested.

## Clean run excerpts

```text
ℹ tests 65
ℹ suites 0
ℹ pass 65
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 340.364834
...........................................
----------------------------------------------------------------------
Ran 43 tests in 0.436s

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
Observe passed: Core trace correlation, no-match, cancellation, timeout, failure, clear during run, reload, summary, WASM, review, keyboard, 320px and local-only requests.
Enterprise Chrome passed: browser download, signing, two producers, replay, two tenant sessions, synthetic metering, regression alert, close and isolation.
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
============================= 104 passed in 5.77s ==============================
waiting for server to shut down.... done
server stopped
Success: no issues found in 3 source files
6 files would be left unchanged.
All matched files use Prettier code style!
found 0 vulnerabilities
```

## Handoff

The preview uses signed file transfer and a trusted local controller. The dashboard enforces tenant scope but cannot protect against someone controlling its host. Console alerts require a read or refresh. Core supplies persistence and replay handling. No live streaming, external alert delivery or permanent browser access. Stop the console and keep the ledger under the owner's retention policy for rollback.
