# G4 engineering checks · 655a67f..98dc3c5

Code Reviewer · 2026-12-26 · [Brief](../briefs/engineering-gates.md) · [Plan](../plans/engineering-gates.md)

## Verdict

Return to build. Criterion 1 fails for contradictory report summaries.

| Severity | Location | Finding | Required change | Resolution |
|---|---|---|---|---|
| MAJOR | tools/check_test_evidence.py lines 73–80 | A contradictory total on testsuites or an explicit unsuccessful status on either container passes verification. | Enforce the pytest container attribute sets or validate aggregate outcomes and totals. Add regression fixtures for both levels. | Open |

## Local evidence

With PYTHONPATH set to the checkout, Python 3.12 and bytecode writes disabled, stdout was

```text
$ python -m pytest -p no:cacheprovider -o addopts= -q tests/test_engineering_evidence.py tests/test_quickstart_languages.py
...........................                                              [100%]
27 passed in 1.96s
```

pytest-asyncio also emitted a deprecation warning for the unset asyncio_default_fixture_loop_scope.

For each row below I built a fresh applications fixture with _report() from tests/test_engineering_evidence.py, set the named XML attribute, wrote the report to a temporary directory and called _run("applications", path). Columns show container, attribute, value, exit code and stdout.

```text
root tests 0 0 applications: 8 distinct passing tests
suite status failed 0 applications: 8 distinct passing tests
root result skipped 0 applications: 8 distinct passing tests
```

## Scope

Reviewed the workflow triggers, permissions, script failure handling, module and HITL selections, guide links and command parity, changelog and merge instructions. The six earlier durable module requirements remain. The Web npm test script runs the TypeScript build through extension. The installed Bot probe changes directory and removes PYTHONPATH. Verified the historical baseline locally.

```text
$ git merge-base --is-ancestor 7783d26 98dc3c5 && echo baseline-reachable
baseline-reachable
```

This review did not execute hosted jobs, browser sessions, installation or PostgreSQL drills.

## Final G4 verdict · 655a67f..b961c1b

**Pass.** The original MAJOR is resolved at b961c1b. No open blockers or majors. The checker restricts both container attribute sets and rejects unexpected text. The new regression cases cover each reported conflict. The durable workflow preserves both historical checks and validates a fresh report first. The workflow tests also check the application and durable job triggers and required commands.

Repeated the original probes, followed by the focused tests in the same environment. Each probe now returns 1. Test output below shows stdout. The same pytest-asyncio warning appeared on stderr.

```text
root tests 0 1  Invalid applications evidence: unexpected pytest summary attributes
suite status failed 1  Invalid applications evidence: unexpected pytest summary attributes
root result skipped 1  Invalid applications evidence: unexpected pytest summary attributes
$ python -m pytest -p no:cacheprovider -o addopts= -q tests/test_engineering_evidence.py tests/test_quickstart_languages.py
................................                                         [100%]
32 passed in 2.37s
$ python -m pytest -p no:cacheprovider -o addopts= -q tests/test_gate_workflows.py tests/test_durable_workflow.py
.........                                                                [100%]
9 passed in 0.29s
```
