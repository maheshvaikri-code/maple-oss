# Observe resilience · 25 December 2026

[Brief](../briefs/observe-resilience.md) · [Decision](../adr/199-observe-resilience.md) · [Plan](../plans/observe-resilience.md) · [Review](../reviews/observe-resilience.md) · [Operator guide](../../apps/maple-web/RESILIENCE.md)

## Work history

b65a9ab established contracts. a469a3f mapped verified provider responses to bounded grants. 2f3e9df added signed incident previews and explicit delivery. 6abf64b added a route-bound outbox. 88d6650 wired the operator commands and tested separate ledgers. 8d481ba added the runbook and changelog. The first targeted unittest command omitted the tests path and failed to import test_resilience. Corrected the invocation and verified the complete suite via discovery.

## Local qualification

Clean git archive of 88d6650 on macOS with Python 3.12.16, offline npm install, disposable PostgreSQL on a private Unix socket, MAPLE_TEST_WEB_PG=1 and MAPLE_PLATFORM_TRIAL=1 for the platform trial. Ran npm test, Python unittest discovery in apps/maple-web/tests, inference, browser, outbox, connected, extension, observe and enterprise Chromium scripts, platform_trial.py, then pytest --no-cov tests/observe. Existing pytest-asyncio fixture scope deprecation warning. Selected output

```text
ℹ tests 65
ℹ suites 0
ℹ pass 65
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
Ran 93 tests in 1.603s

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
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
============================= 104 passed in 5.84s ==============================
waiting for server to shut down.... done
server stopped
```

Black and Flake8 checked nine Python files. Mypy and Bandit covered five runtime files. npm audit used only offline data. git diff --check clean. For the storage load test, inserted 10,000 distinct single-event batches sequentially on a private temporary disk, attempted an additional distinct event, then opened a new Buffer against the same file.

```text
9 files would be left unchanged.
Success: no issues found in 5 source files
found 0 vulnerabilities
10000 queued in 3.051 seconds 6029312 bytes
outbox full
10000 pending after reopen
```

test_resilience covers 50 events, outage after ten, exact row equality, replay, conflicting payload retention, CLI process restart and partial input. Operator guide rehearsal with two real processes, one intentional termination, expected exit 3, restart and exit 0

```text
{"event_id": "one", "pending": 1}
{"attempted": 2, "confirmed": 1, "failed": 1, "pending": 1}
{"attempted": 1, "confirmed": 1, "failed": 0, "pending": 0}
```

## Site rehearsal

Used the pinned Phase 9 Core wheel locally with the archived collector modules. Started two isolated Python processes with separate temporary roots, sent six events, stopped one listener, added twelve, reopened the producer queue and restarted the listener. Verified SHA-256 of sorted serialized event records against the producer after recovery and replay. Local process output

```text
{'count': 6, 'digest': 'd1d776bbc267a94e3ffdfb4128cb3658b77e985b700cc9c5f3ea1df3405b7a12', 'live': False}
{'count': 6, 'digest': 'd1d776bbc267a94e3ffdfb4128cb3658b77e985b700cc9c5f3ea1df3405b7a12', 'live': True}
{'attempted': 13, 'confirmed': 12, 'failed': 1, 'pending': 12}
{'count': 6, 'digest': 'd1d776bbc267a94e3ffdfb4128cb3658b77e985b700cc9c5f3ea1df3405b7a12', 'live': False}
{'count': 18, 'digest': '255f93bf6a613e29a6287a751168daccfe25f2b72b2fbecd93e7e78b9d56bf32', 'live': True}
{'count': 6, 'digest': 'd1d776bbc267a94e3ffdfb4128cb3658b77e985b700cc9c5f3ea1df3405b7a12', 'live': True}
{'attempted': 12, 'confirmed': 12, 'failed': 0, 'pending': 0}
{'attempted': 2, 'confirmed': 2, 'failed': 0, 'pending': 0}
{'count': 18, 'digest': '255f93bf6a613e29a6287a751168daccfe25f2b72b2fbecd93e7e78b9d56bf32', 'live': False}
{'clean': True, 'oom': 0}
{'count': 18, 'digest': '255f93bf6a613e29a6287a751168daccfe25f2b72b2fbecd93e7e78b9d56bf32', 'live': False}
{'clean': True, 'oom': 0}
trial complete 18 events 0.421
```

Three-host qualification still requires fresh production monitoring confirmation and site admission. Do not reuse Phase 9 authorization. Use one capped disposable KVM job and delegated aroora scopes with Phase 9 limits. Use the Mac as producer over pinned loopback tunnels to independent Linux collectors. Verify both roots cleaned, no OOM kills and both units inactive. Halt on a stop signal, failed admission or any ledger mismatch. No Linux run, provider connection, external message, database promotion or 24-hour soak is claimed here. Roll back by stopping private processes and retaining pending rows and ledgers under operator policy.
