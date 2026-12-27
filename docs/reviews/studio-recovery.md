# Resident pool recovery review

**G4 pass** · Code Reviewer · 2026-12-27 · `c6c73cf..53c0470`

Reviewed the [brief](../briefs/studio-recovery.md), [plan](../plans/studio-recovery.md), implementation and tests alongside the [drill instructions](../studio-recovery.md). No findings in the reviewed code. The README, changelog, site qualification and release evidence fall outside this diff. This verdict covers the private local drill only.

## Checks

- Traced process exit after MAPLE verification and before settlement. The supervisor retains the pipes, the replacement claims under a new owner and epoch, and the final checks cover individual attempts, placement, stale settlement and control state.
- Traced synchronous peer verification, replay and all five tables through shutdown, storage relocation and promotion. The writer-only path preserves the live lease and answer.
- Checked the fixed worker environment and process limits. Workers share a trusted account. The archive verifier hashes the bounded bytes before parsing them, validates members before creating output and refuses existing targets. The expected digest and verifier require independent trust.

## Local evidence

The working tools and tests matched `53c0470` via `git diff --quiet 53c0470 -- tools tests`. Selected output on Darwin with Python 3.12.16 follows. The first run skipped the opt-in PostgreSQL cases. The second enabled all seven. Both emitted the pytest-asyncio fixture loop scope deprecation warning.

```text
$ python -m pytest -q tests/test_recovery_gateway.py tests/test_studio_artifact.py tests/durable/test_studio_{replica,recovery_drill}.py
======================== 17 passed, 7 skipped in 3.82s =========================
$ MAPLE_TEST_POSTGRES=1 python -m pytest -q -m durable tests/durable/test_studio_{replica,recovery_drill}.py
============================== 7 passed in 25.52s ==============================
```

In an additional disposable pair, I populated both batches and wrapped `_snapshot` to return an empty batches list only once the offline directory existed. I checked the directory and queried `pg_is_in_recovery()` on the standby after promotion refused the discrepancy.

```text
lifecycle parity lost after fencing
offline: True still in recovery: True
```
