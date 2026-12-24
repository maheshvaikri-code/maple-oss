# G4 recovery boundaries · feat/durable-runtime · 2026-12-24

**Code Reviewer verdict — Pass for the three local drills.** No blocker or
major finding against the [brief](../briefs/recovery-boundaries.md),
[plan](../plans/recovery-boundaries.md) and [ADR 184](../adr/184-recovery-boundaries.md).
Reviewed the disk crash, wire cut and reseed tools and their tests on top
of bdd0b5b.

The crash drill isolates restart log evidence and checks the full run set
before dispatch. The relay withholds the selected protocol frame and
checks both rollback and replay against durable state. Promotion requires
observed process exit, WAL replay and matching receipts. The replacement
must follow the new timeline and return both results. These checks cover
a local database crash and Unix socket disconnect. Physical power loss,
a multi-host partition and a timed soak remain separate qualifications.

## Execution

The default virtual environment lacked pg8000 and reported
`45 passed, 1 skipped in 2.16s`. The prepared PostgreSQL environment
included the driver. Pytest also warned about the unset
`asyncio_default_fixture_loop_scope`. Output excerpts follow.

```console
$ export PATH=/private/tmp/maple-durable-1223/pg/bin:/private/tmp/maple-durable-1223/env/bin:$PATH
$ MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -o addopts= -q tests/durable/test_{disk_crash,wire_cut,reseed}_drill.py
..............................................                           [100%]
46 passed in 0.74s
$ python -m tools.durable_disk_crash_drill
private crash lab retained at /tmp/maple-crash-am5ndqc6
APFS device /dev/disk3s5
immediate shutdown with open submission, same-directory WAL redo confirmed
2/2 receipts and results, unfinished submission absent, server stopped
$ python -m tools.durable_reseed_drill
private reseed lab retained at /tmp/maple-reseed-u26k1gb_
primary fenced, receipt reconciled, promoted through _Watermark(cluster=7722914604702710844, timeline=1, position=22816688)
synchronous peer restored after 0.869s on _Watermark(cluster=7722914604702710844, timeline=2, position=22817072)
2/2 receipts and results on replacement, all servers stopped
```

Proceed to G5 for independent security and regression verification.
