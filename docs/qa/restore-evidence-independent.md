# Independent verification of restore evidence

QA Engineer · G5 · 2026-12-23 · Python 3.12.16 · PostgreSQL 17.12

**Targeted checks passed.** Tested `af6a81a..999476f` and repeated the
source checks with the CLI correction in `b4d0131` (evidence.py blob `4adb30c`,
test_evidence.py blob `fef032c`). Excluded the unrelated README change.
The [main QA report](restore-evidence.md) tracks final package qualification
and R4 full regression. Security sign-off is separate.

## Acceptance checks

| Brief | Executed checks | Result |
| --- | --- | --- |
| R1 | Operator scope, direct table access, login change, read-only snapshot spanning a concurrent commit, missing ledger, cross-workspace isolation | Passed. A separate run against an incomplete installation and a role subject to row filtering also failed closed. |
| R2 | Exact bytes, independent pin, malformed and duplicate fields, changed counts and same-count updates, CLI errors and canaries | Passed. Invalid inputs made zero inventory calls in boundary probes. |
| R3 | Stopped copy against two cutovers, CLI and API, wrong pin, re-capture after comparison | Passed. The early reference matched. The late reference flagged exactly coordination, grants and mail. |
| R4 | Checked changed paths for edits to existing runtime, installers and dependencies | None found. Full regression tracked separately. |

## Reproduction and evidence

Private socket, local synthetic data, MAPLE_TEST_POSTGRES=1 and
MAPLE_TEST_HARNESS_DRILL=1. The pytest-asyncio plugin warned that
`asyncio_default_fixture_loop_scope` is unset.

```console
$ python -m pytest tests/durable/test_evidence.py tests/durable/test_inventory.py tests/durable/test_restore_evidence.py -q -o addopts= -rs --tb=short
...........................                                              [100%]
27 passed in 2.40s
```

Ran the cold-copy drill from the extracted verification directory with
the installed 999476f wheel. Confirmed the module came from site-packages.

```console
$ MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -o addopts= -q -rs tests/durable/test_restore_evidence.py
.                                                                        [100%]
1 passed in 2.21s
```

Additional installed-wheel probes used a fresh cluster. Enabled row-level
security on coordination history without a policy for the operator.
Inserted versions in three batches and compared each to the previous pin.

```text
incomplete installation DATABASE_ERROR
511 ('coordination',)
512 ('coordination',)
513 ('coordination',)
filtered operator FORBIDDEN
```

Boundary probes used separately pinned inputs with a stub inventory.
The last value is the number of inventory calls. Byte tests used empty
or space-padded manifests.

```text
bytes 0 ('INVALID_EVIDENCE', 0)
bytes 16383 ('INVALID_EVIDENCE', 0)
bytes 16384 ('INVALID_EVIDENCE', 0)
bytes 16385 ('UNTRUSTED_EVIDENCE', 0)
count 9223372036854775806 (('capacity',), 1)
count 9223372036854775807 (('capacity',), 1)
count 9223372036854775808 ('INVALID_EVIDENCE', 0)
workspace 0 ('INVALID_WORKSPACE', 0)
workspace 1 ((), 1)
workspace 99 ((), 1)
workspace 100 ((), 1)
workspace 101 ('INVALID_WORKSPACE', 0)
unicode ('INVALID_WORKSPACE', 0)
```

## G4 finding recheck

Repeated the source suite after the CLI correction, including mixed help
flags and literal names after `--`. Replayed the reviewer's reproducer.
Standalone comparison help still prints usage.

```console
$ python -m pytest tests/durable/test_evidence.py tests/durable/test_inventory.py tests/durable/test_restore_evidence.py -q -o addopts= -rs --tb=short
...............................                                          [100%]
31 passed in 2.66s
$ python -m maple.durable.evidence compare --help nonexistent --sha256 bad
Check arguments, reference, pin and database access. See --help.
$ echo "$?"
2
```

No additional defects found in this scope.
