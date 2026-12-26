# G4 code review of guarded distributed execution

Code Reviewer · 2026-12-25 · `3a23e05..131c9fe`

Reviewed the [brief](../briefs/distributed-guardrails.md), [plan](../plans/distributed-guardrails.md) and [ADR 214](../adr/214-distributed-guardrails.md).

## Findings

**[BLOCKER] Found at c8e29c6 · maple/durable/guarded.sql lines 101–110.** The claim operation reads the clock twice. With an outstanding intent, the first check can observe a valid lease while the second observes expiry. The second branch then transfers ownership and advances the generation despite the outstanding intent. Dispatch still checks for a pending effect, so this finding does not establish duplicate execution. It does allow a new lease to delay reconciliation and changes the worker's expected result. Evaluate expiry once under the run lock and exclude pending intents from ordinary reclamation. Cover active and expired pending claims, including preservation of generation and intent.

Rechecked at `390aac1`. The locked claim uses one timestamp and a null intent predicate. The new authority regression checks an inconsistent ready row with pending intent. A static count on each revision from the claim conditional up to the generation update gave the following output.

```text
c8e29c6 claim clock reads 2 reclaim excludes intent 0
390aac1 claim clock reads 1 reclaim excludes intent 1
```

**[MAJOR] Found at 390aac1 · maple/durable/guarded.sql lines 97 and 128–132.** The new reviewer grant lock can wait beyond the worker registration deadline. The subsequent checks cover the approval and run lease only. A short-lived registration could therefore authorize a dispatch after expiry. Recheck worker eligibility after the reviewer lock or acquire the reviewer lock before worker validation. Exercise an expired registration while the run lease and approval remain active.

Rechecked at `131c9fe`. Contested reviewer grants yield a fresh request without waiting. The new regression holds the grant in another transaction and asserts the handler never starts. The authority checks worker eligibility again before consuming the approval. Static evidence from `grep -n -E 'SKIP LOCKED|require_worker' maple/durable/guarded.sql` follows.

```text
97:        PERFORM require_worker(ws,b->>'agent',b->>'token',capability);
129:                        AND g.role_name='approver' AND g.capability='' FOR SHARE SKIP LOCKED;
131:                    PERFORM require_worker(ws,b->>'agent',b->>'token',capability);
```

## Scope and evidence

Reviewed admission, compiled workflow boundaries, fork dispatch, exact visit binding, retirement, identity fencing, error redaction and recovery. The diff adds a private backend and leaves local compilation unchanged. Operator notes and changelog remain outside this review slice.

Executed the two non-database suites on the shared checkout with the additional future annotations import in eaa1cb7. PostgreSQL tests were inspected only. SQL finding is from control flow analysis.

```text
$ python -m pytest -p no:cacheprovider -q tests/durable/test_guard{_step,ed_plan}.py
tests/durable/test_guard_step.py ........                                [ 21%]
tests/durable/test_guarded_plan.py .............................         [100%]
============================== 37 passed in 2.83s ==============================
```

## Verdict

G4 pass at `131c9fe`. Both code findings are resolved on inspection. G5 owns live PostgreSQL execution of the regressions.
