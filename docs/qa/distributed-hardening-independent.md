# Independent G5 verification of distributed hardening

**QA Engineer · 2026-12-23 · Pass for the local candidate**

Tested the changes from `98b90fc` to `e3189f4012da872443f1619581a6e9b44cb8aacd`.
Python 3.12.16, PostgreSQL 17.12 and nats-server 2.10.29 ran locally.
The two fresh database labs used private Unix sockets and stopped after
execution. NATS used loopback. Security sign-off is separate.

## Acceptance evidence

| Brief | Executed checks | Result |
|---|---|---|
| 1 | Mutual TLS round trip, hostile frames, denied routes, forged sender, separation policy and ordinary transport refusals | Pass |
| 2 | Standby and primary checks, wrong and absent evidence, terminal and incomplete retention histories, independent ledger size probes | Pass |
| 3 | Distinct PostgreSQL logins, stale and unauthorized actors, racing updates, secure handoff, memory size and version limits | Pass |
| 4 | Remote spans, rollback, expired and conflicting replays, concurrent reordered submissions and restart | Pass |
| 5 | Focused regression, local manifest verification, package source comparison and offline wheel quickstart | Pass |

## Regression output

Fresh temporary cluster with `MAPLE_TEST_POSTGRES=1` and
`MAPLE_TEST_HARNESS_DRILL=1`, loopback NATS on port 24359.

```text
python -m pytest tests/broker/test_secure_nats.py tests/durable tests/harness tests/monitoring -q -o addopts= -rs --tb=short
429 passed in 15.36s
python -m pytest tests/broker/test_transport_security_capability.py tests/security/test_separation.py tests/test_ci_workflows.py -q -o addopts= -rs --tb=short
77 passed in 0.13s
```

No skips or failures in these runs. pytest-asyncio warned about an unset
default fixture loop scope. The separate full regression log supplied by
the build workspace reported the following result. I did not rerun that
entire suite.

```text
2939 passed, 7 skipped, 5 subtests passed in 311.03s (0:05:11)
```

## Independent boundary probes

Used the real TLS fixture with a metadata padding string adjusted to the
serialized UTF-8 byte count. Compared each received message with the sent
message. Tested each link field at the same length using distinct tokens.

```text
route token 63 accepted
route token 64 accepted
route token 65 rejected
262143 delivered
262144 delivered
262145 Secure envelope too large
```

A second disposable primary used repeated ASCII workspace and item names,
JSON strings with quotes included in their byte counts, absent-key writes
and distinct UUIDs against an empty receipt table. Both valid workspaces
used a retention window of 36,500 days.

```text
workspace 99 RetentionReport(held=0, candidate_count=0, candidates=())
workspace 100 RetentionReport(held=0, candidate_count=0, candidates=())
workspace 101 FORBIDDEN
JSON bytes 65535 key 127 accepted
JSON bytes 65536 key 128 accepted
JSON bytes 65537 INVALID_JSON
expected 9223372036854775806 STALE_VERSION
expected 9223372036854775807 STALE_VERSION
expected 9223372036854775808 INVALID_VERSION
ledger 99999 ('FENCE_UNCONFIRMED', 'DISPATCH_UNCONFIRMED', 'WATERMARK_MISSING', 'NOT_STANDBY', 'LEDGER_MISMATCH')
ledger 100000 ('FENCE_UNCONFIRMED', 'DISPATCH_UNCONFIRMED', 'WATERMARK_MISSING', 'NOT_STANDBY', 'LEDGER_MISMATCH')
ledger 100001 INVALID_LEDGER
```

Eight threads submitted two copies of a shuffled sequence of 30 outcomes
per producer for two producers, with seed 1 and replay window 3. Resent
each stream in order, asserted exactly 60 successful new commits and
reopened the ledger with the roster reversed.

```text
roster 1023 accepted
roster 1024 accepted
roster 1025 rejected
window 4095 accepted
window 4096 accepted
window 4097 rejected
restart {'total': 60, 'passed': 30, 'failed': 30}
```

## Package verification

Verified the ten entries in `SHA256SUMS` under `dist/2.3.0.dev0+ge3189f4`.
Compared each changed library file in both archives byte for byte with
`git show e3189f4:<path>`. Installed the wheel with `--no-index --no-deps`
into a fresh temporary directory, checked the import path and ran the
bundled quickstart using the lab's existing dependencies.

```text
maple/broker/secure_nats.py wheel and sdist match git
maple/durable/coordination.py wheel and sdist match git
maple/durable/readiness.py wheel and sdist match git
maple/monitoring/distributed.py wheel and sdist match git
maple/security/separation.py wheel and sdist match git
Successfully installed maple-oss-2.3.0.dev0+ge3189f4
2.3.0.dev0+ge3189f4 quickstart passed
```

No new defects observed. Physical host independence, live infrastructure,
production fencing, release and the deferred full-rate soak remain unverified.
Phase 6 remains open.
