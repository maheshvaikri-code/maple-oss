# G4 code review • Studio multisite • 49f76d4..aea08b3

Code Reviewer · 2026-12-27 · [Brief](../briefs/studio-multisite.md) · [Plan](../plans/studio-multisite.md)

**Pass for the private synthetic code slice.** No open findings in the reviewed changes.

The witness takes a directory lock and persists an exclusive claim before any callback. Tests cover contention, rejected approvals, failed persistence and exit during promotion. The local supervisor withdraws the first gateway before capture and checks the archive, retired storage and peer before proceeding. The replay checks tolerate a disconnected receiver after fencing. Physical site identity and independent fence verification remain caller responsibilities. The digest includes all five Life tables and compares the sequence's WAL reservation ceiling, allowing unused numbers to be skipped on promotion.

I checked the stale settlement attempt against the new live lease, the single retried reservation, credential rotation history and the final empty claim on timeline 3. The tests include rejected stale transfers, a missing fence and a changed archive. No public SDK or dependency changes.

The local exercise simulates authorization and discards its witness with its disposable cluster. A physical run requires a persistent witness, separate approval and independent site evidence. Physical execution, README, runbook, diagrams, rollback, changelog and final qualification are outside this commit range and remain separate completion checks.

## Execution

`git diff --check 49f76d4..aea08b3` emitted no output. With the local durable environment and PostgreSQL 17 on PATH, pytest emitted a pytest-asyncio default fixture loop scope deprecation warning and the following result.

```text
$ PYTHONPATH=$PWD MAPLE_TEST_POSTGRES=1 python -m pytest -q -o addopts= -p no:cacheprovider tests/test_studio_handoff.py tests/durable/{test_studio_region,test_regional_gateway,test_studio_multisite_drill}.py
..................................                                       [100%]
34 passed in 26.06s
```
