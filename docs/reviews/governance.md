# Governance G4 review • f7f8e00..d86ef3e

Code Reviewer · 2026-12-26 · [Brief](../briefs/governance.md) · [Plan](../plans/governance.md) · [ADR 227](../adr/227-governance.md)

**Pass.** No open findings. The public facade is opt-in and the existing server
and policy defaults remain unchanged.

## Scope and checks

- Traced permission matching through the existing independent assignment check.
  One grant must match the exact operation's role and purpose with sufficient
  clearance. Replacement validates before swapping versions under lock.
  Admission checks expiry and version again after journal acknowledgement.
- Checked that journal writes serialize expiry, capacity checks and insertion
  in one transaction. Reads verify binding and schema before returning retained
  rows. The aggregate exposes fixed categories and counts only.
- Reviewed loopback assertions for foreign tenants, self-review, successful
  approval and unchanged pending state on journal exhaustion. Checked the CI
  module and required case lists against the tests and the operator guidance
  against the implemented contract.

A recorded allow can precede expiry or replacement during journal I/O. The
last check can still refuse dispatch. Operators need workflow receipts to
verify effects, as documented.

## Local evidence

Targeted run at d86ef3e. The full regression suite is tracked separately.
Pytest also emitted a deprecation warning for the unset asyncio fixture loop
scope. Command and result excerpt follow.

```text
/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/security/test_{managed_policy,governance_journal,governance_report}.py tests/autonomy/test_managed_governance.py tests/test_engineering_evidence.py -k 'governance or managed'
............................                                             [100%]
28 passed, 35 deselected in 1.49s
```
