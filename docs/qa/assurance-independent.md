# Phase 8 independent QA

**Offline verdict — PASS.** The targeted suite passed on the first run at
`9cf790cf8e10e27898c3f855eee351f556d49b1f` (base `956fe5c`). No defects
surfaced in this run. Full G5 remains subject to the separate PostgreSQL 17
labs, regression results and security review for the final candidate.

## Execution

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/durable/test_assurance*.py
.........................................................                [100%]
57 passed in 0.10s
```

Pytest also emitted this warning (excerpt).

```text
PytestDeprecationWarning: The configuration option "asyncio_default_fixture_loop_scope" is unset.
```

## Coverage against the brief

| Criterion | Offline checks that passed |
| --- | --- |
| 1. Restore | Damaged trees and copy corruption prevented startup. Replaced inventory, inventory drift and missing, changed or extra receipts failed reconciliation checks. |
| 2. Failover | Candidate receipt mismatch blocked promotion and consumed authorization. Both dispatch states were checked for receipt and result mismatches. Unexpected refusal codes failed. |
| 3. Partition and wire | Local SQLite ledgers with missing, changed, opaque or extra deliveries failed. Accepted stale writes raised errors. Orphan rows, changed replay identity, accepted conflicts and duplicate work blocked dispatch. |
| 4. Rolling and upgrade | Tests rejected repeat claims, wrong workers, changed results or receipts, lost registration, startup timeout and invalid upgrade marker sequences. A stuck mock child was killed and reaped. |
| 5. Decision | Synthetic complete evidence produced the expected five acknowledgements and zero loss. Missing or malformed counters, an absent scenario, a failed lab and loss prevented success. The restore fixture accepted 60,000,000,000 ns. Each timing field rejected 60,000,000,001 ns. The workflow test found the required qualification step. |

The offline suite does not measure recovery times or prove availability, WAL replay,
actual process overlap, migration success or receipt preservation on live nodes.
The exact ceiling minus one nanosecond was not a separate fixture.
