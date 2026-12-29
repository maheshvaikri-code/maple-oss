# Phase 45 · Enterprise qualification review

Code Reviewer · G4 · 2026-12-29 · `8856655a..0d1adaa5`

Reviewed the [brief](../briefs/enterprise-qualification.md), [plan](../plans/enterprise-qualification.md) and [ADR 257](../adr/257-enterprise-qualification.md).

## Findings and decision

**G4 pass.** One MAJOR finding resolved at `0d1adaa5`. No open findings.

**MAJOR 1, resolved** · At `78ddbf3a` · `tools/_qualification_batches.py:100–102` · The timing check accepts an impossible batch. Set each of the four medians to `700000000.0` ns and each p95 to `700000000` ns. The parser counts 28 seconds. In each sorted sample of 20, positions 10 and 11 sum to twice the median, positions 12 through 18 are at least the median rounded up, and positions 19 and 20 are at least p95. This requires at least 30.8 seconds across four sequential checks. The process timeout still stops slow children, but a malformed report can pass. The fix enforces that stronger lower bound and adds `test_combined_minimum_exceeds_process_deadline`.

## Scope and evidence

The diff preserves local v1 evidence, snapshots flat results before comparison, rejects invalid first results and missing checks, and compares canonical fixture identities across workers. The real subprocess test exercises all three workers from another working directory. The failure tests cover redaction, timeout, partial completion and drift. The CI step matches the documented command and leaves release authority unchanged. Hosted execution and full regression remain separate verification gates.

```text
$ pytest -o addopts= -q tests/test_enterprise_{acceptance,evidence,qualification}.py tests/test_qualification_batches.py
....................................................................     [100%]
68 passed in 0.65s
```

A focused pytest session with a session-finish probe passed the four measurements above to `_parse` with 20 completions per check and a syntactically valid fingerprint. Output excerpt follows.

```text
...................................                                      [100%]30.8 s minimum accepted

35 passed in 0.55s
```

The sessions emitted the pytest-asyncio deprecation warning for unset `asyncio_default_fixture_loop_scope`.

## Recheck at `0d1adaa5`

The same probe now rejects the impossible batch. The focused suite includes the new regression.

```text
$ pytest -o addopts= -q tests/test_enterprise_{acceptance,evidence,qualification}.py tests/test_qualification_batches.py
.....................................................................    [100%]
69 passed in 0.75s

....................................                                     [100%]30.8 s minimum rejected

36 passed in 0.67s
```
