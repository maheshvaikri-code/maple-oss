# G4 review of site qualification

Code Reviewer · 2026-12-23 · `a612516..c5cd72e` plus compatibility fix `cfb00e8` on `feat/durable-runtime`

Reviewed the [brief](../briefs/site-qualification.md), [plan](../plans/site-qualification.md)
and [ADR-179](../adr/179-site-qualification.md). Excluded the unrelated README edit.

## Findings

| Severity | Location | Finding and remedy | Resolution |
| --- | --- | --- | --- |
| Major | tests/durable/test_site_workflow.py:28 | Python 3.8 evaluates the generic return type during collection. Postpone annotations. | Fixed and rerun on 3.8 |
| Major | tools/site_preflight.py:32 and POSIX test fixtures | Windows CI lacks the POSIX open flags and archive modes. Reject unsupported hosts before opening files and exercise that rejection. Run POSIX filesystem cases on applicable hosts. | Fixed and rerun with simulated Windows |

## Evidence

Ran the local isolated PostgreSQL harness with NATS on port 24921 and
`python -m pytest tests/durable/test_site_workflow.py tests/durable/test_site_handoff.py tests/durable/test_archive.py tests/test_site_preflight.py tests/durable/test_audit.py tests/durable/test_reconcile.py tests/durable/test_identity_drill.py -q -o addopts= -rs --tb=short`.

```text
..................................................................       [100%]
66 passed in 6.69s
```

Ran `python -m pytest -q -o addopts= tests/durable/test_site_workflow.py tests/durable/test_archive.py tests/test_site_preflight.py --tb=short` under Python 3.8.

```text
tests/durable/test_site_workflow.py:28: in <module>
    ) -> dict[str, str]:
E   TypeError: 'type' object is not subscriptable
```

Simulated a missing POSIX flag on macOS by removing `os.O_NOFOLLOW` inside
a temporary patch and calling preflight's file reader.

```text
AttributeError module 'os' has no attribute 'O_NOFOLLOW'
```

## Scope and verdict

The worker checks the expected task and synthetic payload after claiming it.
Verification reads only the existing receipt, history and result. The handoff
test preserves both IDs across local promotion. Archive tests cover conflicting
publication, staging residue, tampering, holds and directory sync failure.
Preflight binds three distinct reports to the pinned wheel and exercise.
Host reports remain advisory. Live infrastructure, separate physical custody,
the assembled ZIP and release approval are outside this code review.

After G3 corrections, the same Python 3.8 command collected successfully.
The four isolated database cases require the live harness. The warning
concerned cryptography's Python 3.8 deprecation. The public CLI rejected
simulated Windows before file access with the same POSIX flag removed.
Native Windows was unavailable. The Python 3.12 live harness then exercised
all seven test files, including both new rejection tests.

```text
43 passed, 4 skipped, 1 warning in 1.97s
Preflight rejected. Check wheel, host requirements and report freshness.
1
68 passed in 6.69s
```

**G4 pass.** Both major findings resolved. No remaining blockers.

### Additional harness check

Also reviewed the working-tree change to `maple/harness/drill.py` and its
tests. The retained lab checks ancestry, permissions and socket path length
before cluster creation. This extends the original plan to the local drill.
Ran `MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -q -o addopts= tests/harness/test_drill.py --tb=short` with PostgreSQL 17 on PATH.

```text
9 passed in 2.96s
```
