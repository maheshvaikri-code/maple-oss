# MAPLE Web Observe · local qualification

24 December 2026 · feat/maple-web · [Operator guide](../../apps/maple-web/README.md#inspect-browser-runs-with-maple-observe) · [Independent reviews](../reviews/web-observe.md)

## Work history

- 2ecb516 established the private contract. 5975572 added independent evaluation and bounded history. Initial page test timed out awaiting the first count before integration.
- 542432c connected both pages. A real pointer check at 320px found the fixed Bot launcher obscuring Clear history. Reserved bottom space and preserved a regression. Simulated timeout and worker errors, cancellation, unavailable diagnostics, manual downloads, keyboard selection, no-match and clearing in flight.
- 59cfb00 corrected the missing container case. Before the fix the regression stopped at `locator('#local').filter({ hasText: 'Sum 120' })`. With the fix the desk ran even when the optional element was removed.
- Verified a Git archive of 59cfb00 with Node 24.24.0, Python 3.12.16 and disposable PostgreSQL 17.12 on a private Unix socket. Installed the existing lockfile offline and ran npm test, Python unittest discovery under tests with MAPLE_TEST_WEB_PG=1, then the inference, browser, outbox, connected, extension and observe Playwright suites. The extension used the local server at port 4173. Its Observe module matched the archive build.
- For the separate platform trial the local PostgreSQL distribution lacked psql. The first setup stopped with `zsh:1: command not found: psql`. Used the same local Python database driver as the integration tests to provision the four disposable principals per PLATFORM.md. Ran tests/platform_trial.py with MAPLE_PLATFORM_TRIAL=1. Both workflows ran and the private database stopped. No production, multi-host, remote model or soak activity.
- TypeScript strict build, Prettier, Black and mypy for gateway.py passed. The npm advisory audit used an offline cache.

## Output excerpts

```text
ℹ tests 65
ℹ suites 0
ℹ pass 65
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 340.061333
............................
----------------------------------------------------------------------
Ran 28 tests in 0.413s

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
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
waiting for server to shut down.... done
server stopped
All matched files use Prettier code style!
1 file would be left unchanged.
found 0 vulnerabilities
Success: no issues found in 1 source file
Running Observe module matches clean build
```

## Limits

Synthetic local tests only. No certification of screen-reader behavior or production load. The page gives a bounded diagnostic view. IDs can be correlated, downloads are unsigned and the operator controls retention. The classifier fixture scores above describe the existing inference tests. Live tickets receive no accuracy score. No public SDK or Core schema change. Roll back by serving the prior matched app and gateway build together. No data migration.
