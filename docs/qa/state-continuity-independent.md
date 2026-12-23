# Independent QA for state continuity

QA Engineer · 2026-12-23 · Source candidate `ac2585c` against `c43fdec`

**Pass for the source recovery drill.** The installed kit needs separate
verification for SC4. The security review and broader regression results
are separate from this focused test. No blocking defect reproduced.

## Recovery and isolation

| Criterion | Observations from live checks |
| --- | --- |
| SC1 | The second login read the original transcript and fact. Stale edits and conflicting retries preserved them. Concurrent appends produced one version. A full transcript accepted an identical replay and refused turn 129. |
| SC2 | The sender exited after submission. Another process found the request by polling. The returning sender recovered the reply by resubmission. Concurrent identical submissions returned one ID. Changed replies, malformed IDs and unauthorized reads failed. |
| SC3 | A scan while the owner retained access returned nothing. Two scans after revocation yielded one transfer. History recorded both old versions and the successor as actor and owner at version 3. Regranting the old owner did not permit a late write. |
| SC4 | Three spawned processes exercised the flow. The cold drill stopped PostgreSQL, copied storage and started the copy. The restored ID, grant denial and checkpoint matched before recovery. Same-key requests in distinct workspaces stayed separate. |

## Reproduction and output

Used fresh private Unix socket clusters, synthetic roles and the drill flag.
The lab also started NATS on loopback port 24617. The recovery drill uses
PostgreSQL directly. With the disposable database environment configured, run

```sh
MAPLE_TEST_POSTGRES=1 MAPLE_TEST_HARNESS_DRILL=1 python -m pytest \
  tests/durable/test_state_continuity.py tests/durable/test_succession.py \
  tests/durable/test_exchange.py tests/durable/test_shared_context.py \
  -v -o addopts= -rs --tb=short
```

Selected lines from verbose output and the second cluster's quiet run

```text
tests/durable/test_state_continuity.py::test_recover_context_assignment_and_lost_receipt PASSED [  4%]
tests/durable/test_state_continuity.py::test_cold_restore_preserves_grants_pending_mail_and_succession PASSED [  8%]
============================== 23 passed in 4.01s ==============================
23 passed in 4.07s
```

The quiet run warned that pytest-asyncio's default fixture loop scope is
unset. Neither run skipped any case.

## Additional independent probes

A separate cluster used two participant logins. UTF-8 turns at 8191 and
8192 bytes succeeded, and 8193 failed. JSON string payloads counted both
quote bytes. A rejected 65537-byte reply left the request pending, then a
65536-byte reply round-tripped. Selected probe output follows.

```text
Python 3.12.16
pg_ctl (PostgreSQL) 17.12
workspace, key and JSON bytes 99 127 65535
oversize turn INVALID_TURN
version -1 INVALID_VERSION
version 9223372036854775806 STALE_VERSION
version 9223372036854775807 STALE_VERSION
version 9223372036854775808 INVALID_VERSION
workspace, key and JSON bytes 100 128 65536
oversize reply INVALID_JSON
oversize key INVALID_OPERATION
oversize workspace INVALID_OPERATION
depth 31 OK
depth 32 OK
depth 33 INVALID_JSON
```

The sender deliberately discarded a committed receipt. The lab did not
interrupt a commit, simulate host loss, or replay an external action.
