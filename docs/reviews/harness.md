# MAPLE Harness review

G4 · Code Reviewer · December 23 · [Brief](../briefs/harness.md) · [Plan](../plans/harness.md)

Reviewed changes since `cde65c5` through `ae2c1a0` plus working tree fixes and documentation, including the untracked operator guide. The unrelated README edits were excluded.

## Findings

| Severity | Initial location | Finding and recommendation | Status |
| --- | --- | --- | --- |
| MAJOR | maple/harness/runner.py:165 | A tool can accidentally change its own expected output through a shared mutable list. Capture the expectation before dispatch and test for mismatches after mutation. | Fixed and verified below |
| MINOR | maple/harness/runner.py:154 | A declared spend of 10**4500 breaks JSON serialization on Python 3.12. Reject unreportable costs before dispatch and document limits. | Fixed and verified below |

## Evidence

In the durable virtual environment, `python -m pytest tests/harness -o addopts= -q -m 'not durable'` reported an unset pytest-asyncio fixture loop scope warning and this result.

```text
66 passed, 2 deselected in 0.08s
```

A local tool appended 1 to a shared empty list, then returned that list as a successful Result. Passing the original list as expected_output produced this incorrect success. A second call with a declared cost and cap of 10**4500 raised the following error when encoding the report with json.dumps.

```text
HarnessReport(passed=True, reason='passed', attempted_tools=('post',), spent=1, outcome_passed=True, trajectory_passed=True)
Exceeds the limit (4300 digits) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit
```

## Recheck

Re-ran both probes after the builder copied the expectation before dispatch and bounded both costs and budgets. The list still held exactly one item after the budget error. The CLI rejected the oversized budget with exit 2. Re-ran the same offline pytest command including four new regression cases.

```text
HarnessReport(passed=False, reason='evaluation_failed', attempted_tools=('post',), spent=1, outcome_passed=False, trajectory_passed=True)
max_cost must be an integer in 0..2**53-1 [1]
$ python -m maple.cli harness run --max-cost 9007199254740992
{"error": "INVALID_ARGUMENT", "hint": "See maple harness --help"}
$ echo $?
2
70 passed, 2 deselected in 0.08s
```

## Scope

Reviewed registry validation, approval isolation, limits, evaluation, CLI exit codes and field selection. Checked receipt projection against the durable SQL status view and task bounds. Traced child termination after SQLite commit, distinct reviewer login, lease recovery, receipt replay and both ledger assertions. The durable workflow runs the two integration tests. This review did not access running labs. Live integration and wheel evidence belong to G5.

## Verdict

G4 pass. Both findings resolved. Proceed to G5.
