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

## Monitored three-host trial · 25 December 2026, 16:18 UTC

**Passed for bounded telemetry replication.** The operator authorized one capped KVM job during a fresh monitoring window. Runtime sources matched the reviewed archive at 88d6650 byte for byte at branch head ac64663. Core, preflight and project metadata were unchanged from 6cd2698. The controller checked the [previously pinned wheel and offline bundle](observe-operations.md) before transfer. The Mac sender's ops_buffer.py SHA-256 was a2abcf2c90d3392369b68fd054e09bb3c55957219e6d21b8aca9b301dc3b4e29. The collector's ops.py SHA-256 was 926b1bf13e5be1e1ada3e6a95ab2f897bc5ccbe4b61381f64cc002174be1801f.

Admission checked pinned SSH identities, hostnames, time synchronization, no competing MAPLE unit on the KVM, load below 10 and at least 4 GiB available. KVM reported 3.70 and 41605460 KiB. Both workers checked their cgroup limits and temporary filesystems. Aroora ran in a delegated user scope with 100% CPU, 768 MiB, no swap and 64 tasks. The single KVM dynamic-user service used 50% CPU, nice 19, 512 MiB, no swap, 48 tasks, 256 MiB temporary storage, localhost only and a 220-second limit. Controller deadline was 160 seconds.

The Mac forwarded separate loopback ports through SSH to the two disposable SQLite collectors. Primary denotes aroora and standby denotes KVM in the preflight tool. Both accepted traffic. PostgreSQL version reporting was a toolchain check only.

| Checkpoint | Aroora rows | KVM rows | Pending events |
|---|---:|---:|---:|
| First six events | 6 | 6 | 0 |
| Aroora listener stopped, twelve more sent | 6 | 18 | 12 |
| Queue reopened, listener restored and missing copies drained | 18 | 18 | 0 |
| First event replayed and both ledgers inspected | 18 | 18 | 0 |

One connection refusal was intentional. The failed leg stopped at its first gap. The surviving collector accepted all twelve new events. Reopening the queue in the same Mac process preserved twelve pending rows. The controller explicitly triggered recovery and replay. The final counts and SHA-256 digests over sorted full JSON event records matched the producer. The intermediate post-repair row counts are inferred from confirmations and the final inspection. Both temporary roots were removed and neither unit recorded an OOM kill.

```text
primary maple-web-ops2bfd33db.scope postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
standby maple-web-ops2bfd33db.service postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
preflight_passed 2.3.0.dev0+g6cd2698
{'count': 0, 'digest': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'live': True}
{'count': 0, 'digest': '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945', 'live': True}
{'attempted': 12, 'confirmed': 12, 'failed': 0, 'pending': 0}
{'count': 6, 'digest': 'eaded0d930de72905cf51a5b2f98607ce7d5123843311334370bc7c74ae51ab1', 'live': False}
{'count': 6, 'digest': 'eaded0d930de72905cf51a5b2f98607ce7d5123843311334370bc7c74ae51ab1', 'live': True}
channel 2: open failed: connect failed: Connection refused
{'attempted': 13, 'confirmed': 12, 'failed': 1, 'pending': 12}
{'count': 6, 'digest': 'eaded0d930de72905cf51a5b2f98607ce7d5123843311334370bc7c74ae51ab1', 'live': False}
{'count': 18, 'digest': '0f61368ef35d858fd9aa9a34aaa96e7df1cc83030a407344b400dbaed8e590fa', 'live': True}
{'count': 6, 'digest': 'eaded0d930de72905cf51a5b2f98607ce7d5123843311334370bc7c74ae51ab1', 'live': True}
{'attempted': 12, 'confirmed': 12, 'failed': 0, 'pending': 0}
{'attempted': 2, 'confirmed': 2, 'failed': 0, 'pending': 0}
{'count': 18, 'digest': '0f61368ef35d858fd9aa9a34aaa96e7df1cc83030a407344b400dbaed8e590fa', 'live': False}
{'clean': True, 'cpu_usec': 718655, 'peak': 105930752, 'oom': 0, 'load': 0.0068359375}
{'count': 18, 'digest': '0f61368ef35d858fd9aa9a34aaa96e7df1cc83030a407344b400dbaed8e590fa', 'live': False}
{'clean': True, 'cpu_usec': 4368154, 'peak': 103649280, 'oom': 0, 'load': 3.68408203125}
trial complete 18 events 14.123
```

Post-run KVM service state, memory and load followed by aroora scope state

```text
inactive
MemAvailable:   41591224 kB
3.71 4.27 4.40 1/1273 3068334
inactive
LoadState=not-found
ActiveState=inactive
```

The initial cleanup wrapper expected status 3 from the aroora inactive check. A separate delegated scope confirmed the transient unit was already gone. No additional KVM workload was launched. Aroora remained powered on.

This exercised listener failure and restored delivery, without killing a host, destroying storage, restarting the sender process or electing a database writer. It does not establish a sustained throughput, an availability target, production readiness or the health of unrelated services. No live provider, incident endpoint, deployment or 24-hour soak was involved.
