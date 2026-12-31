# Web Network · qualification on 30 December 2026

**Scope** — private single-machine simulation on macOS. See the [phase matrix](../plans/web-network-lab-qualification.md), [guide](../../apps/maple-web/NETWORK-LAB.md), [code review](../reviews/web-network-lab.md), [independent QA](web-network-lab-independent.md) and [security sign-off](web-network-lab-security.md).

## Work history

1. Defined additive local contracts and the owner-selected simulation boundary. Confirmed the direct comparison, network and signed-desk checks. Implemented the private graph engine, SQLite relay and Studio UI independently.
2. Connected one-use browser identities to the relay and pinned Agent Harness versions. A peer confirms a single lookup against an in-process MCP fixture through Connect. The operator advances a job manually. Review and approved replay use committed evidence.
3. Exercised a lost sync acknowledgement, context reload, four browser identities in separate contexts, stale revision, denied disclosure, revoked session, version rollback, verified output and a fresh branch. Checked the independent Web SDK archive for private files.
4. Review found that the original continuity test reconnected between pages. Changed the standalone engine probe to reopen while offline with test-supplied assets and assert offline status. Studio requires connectivity for page reload and reauthentication. The UI now explains missing registrations and rate limits. Fixed a screenshot capture width mismatch using one Chrome session and asserted actual PNG dimensions.
5. Improved the third specialist to independently compare the prior two records and recompute word count. Reproduced failures before the change and verified altered histories are held. Reran the affected Web tests and review checks. No change to the public SDK, direct graph, dependencies or extension.

## Observed results

Root pytest ran with the private PostgreSQL, NATS and harness drill flags. The later changes were scoped to separately discovered Web tests, UI and fixture code. The root suite is a regression baseline. The final isolated Web run includes the changed Python integration. Counts overlap with the focused tests.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7412 passed, 7 skipped, 5 subtests passed in 474.71s (0:07:54)
148 passed, 101 subtests passed in 8.27s
26 passed in 0.48s
ℹ tests 111
ℹ suites 0
ℹ pass 111
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2406.832542
Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state
Mesh Chrome passed · offline resume, lost reply, independent approval, rollback, replay, branch, export and layouts
```

The Web suite also checked the pre-existing local HTTPS fixture with Qwen disabled. The Studio scenario uses the in-process MCP fixture only. The separate [Web Fleet three-engine gate](web-enterprise.md) still lacks Firefox evidence. The Studio design checks cover Chrome on desktop with emulated widths and zoom, with no physical-device or manual assistive technology certification.

A local load probe before the final release-two check used release 1. Six threads each shared the relay and completed 48 total delivery jobs. Every job produced two frames, one successful handbook receipt and two distinct terminal events.

```text
jobs 48 threads 6 elapsed_seconds 0.712
{'completed': 48, 'failed': 0, 'passed': 48, 'tokens': 3456} snapshot_ms 3.3
observe_events 96 export_bytes 51264
lookup_receipts 48
integrity ok
```

These are synthetic timings, not a throughput guarantee. The [repeatable concurrency test](../../apps/maple-web/tests/test_mesh_lab.py) exercises 16 jobs with four workers. The relay tests separately check competing claims, expiry, holds and capacity. Browser tests include a 64-node graph, capped storage, concurrent claims, conflicts and lost acknowledgements.

Black, isort, flake8, mypy and Bandit checked five changed Python files. The TypeScript build passed. The registry advisory scans reported zero known findings for npm and 72 third-party Python packages. No new dependency was introduced. The interactive launcher opened and closed normally. No cloud, cross-host deployment, real partner, persistent worker, extension expansion, push or publication was involved.
