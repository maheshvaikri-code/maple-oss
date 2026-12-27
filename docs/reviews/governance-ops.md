# G4 review of governance operations

Code Reviewer · 2026-12-26 · `945838c..e010fde`

Reviewed the [brief](../briefs/governance-ops.md), [plan](../plans/governance-ops.md)
and [ADR 229](../adr/229-governance-ops.md) against the implementation,
tests, CI evidence lists, changelog and operator guide.

## Findings and verdict

**Pass.** No blocker, major, minor or nit findings in the reviewed scope.

- Checked immutable database proposals, login identity, grants, role reassignment,
  expiry and decision locking. Concurrent approvals compete for the same base
  version. An expired decision raises inside the publication transaction.
- Traced the confirmation to the inspected proposal and verified that rejection
  preserves admission while approval revokes both client grants on a running node.
- Checked strict file parsing, comparisons including order, independent baseline
  handling, drift exit status and aggregate output. Policy and counts are
  separate reads as documented.
- Checked the disposable promotion drill against the stated recovery criteria.
  The [site report](../qa/governance-ops-site.md) separates client and server
  timing and accounts for 96 decisions across two clients. I reviewed that
  evidence without rerunning any remote workload.

## Local evidence

The first targeted run reported `36 passed, 1 skipped in 1.27s` because the
disposable recovery drill requires explicit opt-in. With the local PostgreSQL
lab configured, I enabled that drill and ran all four suites together.

~~~sh
MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -o addopts='' -q tests/security/test_policy_watch.py tests/durable/test_{governance_console,governance_recovery,policy_changes}.py
~~~

~~~text
.....................................                                    [100%]
37 passed in 2.89s
~~~

Pytest also warned about an unset asyncio fixture loop scope. Full regression
and security verification belong to G5.
