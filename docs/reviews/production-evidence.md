# G4 review of production recovery evidence

Code Reviewer · 2027-01-01 · Class M · pending changes against `2efcdb0c`
[Implementation plan](../plans/production-evidence.md)

## Verdict

Pass for the code slice. No blocking, major, minor or style findings.

I reviewed `maple/durable/_inventory.py`, `tests/test_production_evidence.py` and
`tests/test_production_recovery.py` against the release gate SQL and the v1
evidence encoder. Authorization still precedes discovery. The new reads share
the read-only repeatable-read transaction and bind the workspace in every
branch. The original queries still serve ordinary workspaces with an absent
or complete gate. A partial table installation fails closed across the database.
An enrolled workspace also requires an enabled, unconditional row trigger
on insertion. The tests distinguish release drift from history drift and check
that the manifest omits actor names.

The recovery test compares pinned evidence before replay. I inspected that
test and left its execution to G5. Operators must refresh older production
pins at the trusted source because v1 retains the same category names.
Include that instruction in the operator documentation and changelog before release.

## Local PostgreSQL checks

```sh
PATH=/tmp/maple48/labenv/bin:/tmp/maple48/pg/bin:$PATH PYTHONPATH=$PWD:$PWD/apps/maple-bot/src:/tmp/maple48/deps TMPDIR=/private/tmp MAPLE_GRAPH_RESTORE=1 python /tmp/maple-production-qa/run.py tests/test_production_evidence.py tests/durable/test_inventory.py
```

```text
.........                                                                [100%]
9 passed in 2.55s
```

Pytest also emitted a deprecation warning for the unset asyncio fixture loop scope.
