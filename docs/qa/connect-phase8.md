# Phase 8 qualification · 2026-12-25

Private macOS trial, Python 3.12, PostgreSQL 17 and local synthetic fixtures. Baseline c63c49f. Source candidate 46e418c. No partner service, live account, cloud host, hosted CI or soak. Counts below overlap.

## Acceptance evidence

1. Reopening two clients, conflicting administrators, tenant isolation, deployment mismatches, policy replacement, withdrawal, reinstallation and damaged documents are exercised in test_distributed.py. The guard suite tests time, lease membership and single probes. Observe and audit checks include refusal after approval and after resolution.
2. SQLite and PostgreSQL each ran four independent Python processes making six calls apiece against the same per-operation 12-call quota. One additional process exited inside an admitted handler. Another saw busy, waited for the two-second lease, then executed a fresh request. No replay. Both produced the following output.

```text
4 processes Counter({'ok': 12, 'rate_limited': 12})
pinned registry refused after disable and resume, quota retained
lost worker 42 {'state': 'closed', 'condition': 'healthy', 'consecutive_failures': 0, 'in_flight': 0, 'retry_after': 0, 'successes': 1, 'failures': 1, 'expired': 1, 'busy': 1, 'rate_limited': 0, 'circuit_open': 0}
```

3. The first standby setup required matching the primary's connection ceiling. The corrected pair streamed through private Unix sockets with TCP disabled. A separate store trial retained 64 concurrent increments and rejected the standby. For switchover we quiesced activity, compared WAL and every control row, stopped the original writer, verified its socket and PID file absent and moved its data directory out of the configured path with access withheld. We repeated verification and promoted only the disposable local replica. Switching the host connection factory preserved the exhausted quota and revocation. The intervening refusal did not fetch any secrets. Both databases stopped. This demonstrates operator-managed reconnection on one machine. It does not establish independent production fencing, cross-host latency or automatic database failover.

```text
64 concurrent PostgreSQL increments retained
standby read: control_unavailable
replayed 0/15B7470 identical documents 5
waiting for server to shut down.... done
server stopped
writer offline, storage withheld, 3 closed failures, no lookups
replayed 0/15B7470 identical documents 5
waiting for server to promote.... done
server promoted
reconnected ['rate_limited', 'ok', 'denied'] lookups 1
```

4. The Vault trial used an ephemeral certificate and a loopback KV v2 fixture. The same test ran from the installed wheel. Unit fixtures cover unsafe configuration, redirects, malformed and deleted versions, duplicate keys and safe exception handling.

```text
Untrusted certificate rejected before HTTP, 2 verified KV reads, rotation observed
```

5. Chrome 159 verified the offline report at 1440×1000 and 390×844. No remote resource requests. Filter combinations, all three sorts, long names, empty data and print emulation passed. No physical printer or screen reader was tested. Repeated sample exports differed in the live cooldown countdown only.

```text
Tab ['print', 'search', 'policy', 'health', 'sort', 'reset', 'SUMMARY'] Enter opened True
search 1 of 4
no matches ['0 of 4', True]
reset ['4 of 4', 'search']
policy 3 of 4
policy+health 1 of 4
errors []
Chrome exit 0
```

## Verification history

The first selector test used an incomplete Telegram factory fixture. Correcting the fixture left the assertion intact. A preliminary run included broker tests without a server and stopped after four connection failures. Rechecked with a disposable loopback NATS server. The initial staging procedure stamped only the package version. Manifest verification caught the mismatch, then the changelog and badge checks identified the remaining labels. Rebuilt from a fresh archive with the private version applied consistently to package and test version constants, VERSION, README badge and changelog. No test assertions or repository release versions changed.

Source baseline and candidate Connect tests, Black, Flake8, mypy, pip check, offline base audit, broader integration run, staged release checks, default repository selection, isolated broker selection, optional durable and harness run, installed guide and installed Connect suite respectively. isort and git diff --check were silent. The audit used cached December 25 advisory responses for 13 installed base packages. Optional drivers are outside its scope. Pytest emitted an asyncio fixture scope deprecation warning.

```text
1013 passed in 1.54s
1135 passed in 1.86s
234 files would be left unchanged.
0
Success: no issues found in 234 source files
No broken requirements found.
No known vulnerabilities found
1999 passed in 53.32s
16 passed in 0.02s
4396 passed, 147 skipped, 53 deselected, 5 subtests passed in 270.59s (0:04:30)
50 passed, 3 skipped, 4543 deselected in 30.51s
548 passed in 34.17s
All guide examples passed
1135 passed in 1.77s
```

A fresh PostgreSQL instance with private sockets, the recovery drill and a loopback NATS server together enabled the durable and broker markers.

```text
SKIPPED [1] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
186 passed, 1 skipped, 4409 deselected in 55.06s
```

## Combined candidate run

Ran the entire staged suite with the disposable PostgreSQL database, recovery drill and NATS enabled together. Both servers shut down after testing. An installed-wheel inventory check used all shipped factories with synthetic opaque selectors, without invoking providers. Visibility verifies contract metadata and authorization only. Real provider destinations must accept the approved selectors or use a reviewed host mapping.

```text
195 contracts installed and reattached, 195 visible to actor, 0 visible to ungranted
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
4589 passed, 7 skipped, 5 subtests passed in 330.73s (0:05:30)
```
