# MAPLE Web connected verification

24 December 2026 · macOS arm64 · [Setup](../../apps/maple-web/CONNECTED.md) · [Review](../reviews/maple-web-connected.md)

## Work history

| Revision | Work and observation |
|---|---|
| 68c81fc | Recorded the brief, boundaries and contracts on the combined Web branch. |
| 2578fb8 | Added the pure comparison worker, idempotent submission and scoped receipt projection. Tested replay, conflicting input, plan mismatch and workspace isolation. |
| c8428d9 | Bound the gateway to IPv4 loopback. Tested authority, framing, duplicate fields, invalid UTF-8, stalled requests, expiry, rate and concurrency limits, model failures and private pairing. |
| 1bc1c12 | Wired the guide, Bot, Qwen and confirmation UI. Ran the real worker after closing the client page. |
| 1f951ad | Recorded ADR 143 approval and excluded the connected page from offer extraction. A regression reproduced the missing marker check. |
| 1a7efec | Rejected invalid receipts and inconsistent status responses. The old UI stored a malformed receipt and failed with `'bad' !== ''`. Added stale-response and 320 px keyboard checks. |
| 86d252b | Rebuilt a clean Git archive using the lockfile and offline npm cache. Repeated browser, connected and extension checks. |

## Local results

Node 24.24.0, TypeScript 5.9.3 and Python 3.12. Commands ran from apps/maple-web. Python discovery used MAPLE_TEST_WEB_PG=1 with a disposable private socket. Strict mypy checked the seven Python files with imported sources followed silently. Black, isort and flake8 exited successfully. Output excerpts from npm audit, mypy, unittest and npm test follow.

```text
found 0 vulnerabilities
Success: no issues found in 7 source files
Ran 20 tests in 0.237s

OK
ℹ tests 22
ℹ suites 0
ℹ pass 22
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
```

Chrome used temporary profiles. The extension test ran the real toolbar grant in isolated Chromium and drove the packaged popup in a separate extension tab while the demo had focus. An initial dynamic install probe crashed Chromium. Startup loading with the unpacked extension succeeded repeatedly. Native popup visuals, physical devices and assistive technology remain unverified.

```text
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
```

A separate run used an installed local Qwen 3 8B model and two PostgreSQL logins with distinct submitter and worker grants. The test confirmed that the ordered payload omitted supplier names. Repeated submission returned the same receipt. After closing the page, a separate worker process completed the job. A new browser context paired again and retrieved offer two. The model test verified routing and delivery of display text only. The model server and private test cluster were stopped.

```text
Chrome passed: local guide, rejected token, Python Bot, token privacy and local Qwen.
Processed
Chrome passed: renewed consent, anonymous replay, queued receipt and fresh-client worker recovery.
```

## Repository regression

The separate Python suite used a disposable PostgreSQL instance and loopback NATS with the harness drill enabled. The application tests above run separately.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
3454 passed, 7 skipped, 5 subtests passed in 323.49s (0:05:23)
```
