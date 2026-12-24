# Code review of recovery evidence

Code Reviewer · 2026-12-23 · G4 · `af6a81a..999476f` on `feat/durable-runtime` plus the CLI correction (evidence.py blob `4adb30c`)

Reviewed the [brief](../briefs/restore-evidence.md), [ADR-177](../adr/177-restore-evidence.md),
[plan](../plans/restore-evidence.md), operator instructions, both modules
and all three test files. The unrelated README edit is outside this review.

## Findings

| Severity | Location | Finding | Action | Status |
| --- | --- | --- | --- | --- |
| MAJOR | maple/durable/evidence.py, main | A valid workspace or file named `--help` or `-h` can make a comparison exit 0 without checking the reference. Scripts relying on the documented exit status could proceed. | Reserve help for explicit help requests, reject ambiguous comparisons and cover leading hyphens with a regression test. | Fixed and verified |

Reproduced against 999476f.

```console
$ python -m maple.durable.evidence compare --help nonexistent --sha256 bad
usage: python -m maple.durable.evidence compare [-h] --sha256 SHA256
                                                workspace file

positional arguments:
  workspace
  file

options:
  -h, --help       show this help message and exit
  --sha256 SHA256  Independently trusted lowercase SHA-256

Example: compare demo demo.json --sha256 HEX
$ echo "$?"
0
```

## Scope and execution

Verified the workspace predicate and foreign key paths against the nine
tables. The transaction establishes read-only repeatable read before the
operator check. Row fingerprints distinguish SQL NULL from JSON null
and include login capability. The bounded reference parser checks the
trusted digest and reconstructs exact bytes before reading database rows.
The cold-copy exercise uses a separate stopped data directory, compares
both cutovers and checks that rejection leaves the original snapshot intact.
No installer, runtime dependency or application contract changed.

Ran with isolated PostgreSQL 17 and the private drill enabled.

```console
$ python -m pytest tests/durable/test_evidence.py tests/durable/test_inventory.py tests/durable/test_restore_evidence.py -q -o addopts= -rs --tb=short
...........................                                              [100%]
27 passed in 2.33s
```

pytest-asyncio also warned that `asyncio_default_fixture_loop_scope` is unset.
Packaged execution and full regression belong to G5.

## Verdict

Pass to G5. The revised parser enables help only on standalone requests.
The guide uses the option terminator and requires checking the JSON result.
Regression tests cover mixed flags and literal hyphen-prefixed values.
The original probe now fails closed, and standalone comparison help still
exits 0. Repeated the same isolated test command after the fix.

```console
$ python -m maple.durable.evidence compare --help nonexistent --sha256 bad
Check arguments, reference, pin and database access. See --help.
$ echo "$?"
2
$ python -m pytest tests/durable/test_evidence.py tests/durable/test_inventory.py tests/durable/test_restore_evidence.py -q -o addopts= -rs --tb=short
...............................                                          [100%]
31 passed in 2.49s
```
