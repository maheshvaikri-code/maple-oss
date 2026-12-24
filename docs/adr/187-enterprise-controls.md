# 187 · Separate authority from execution

Use private adapters around existing durable contracts. Opt in per site.
A failed network check cannot establish exclusion. A separate controller
must hold writer exclusion through promotion and prevent stale retries.
An uncertain result stops automation. Rotate trust through a coordinated
drain and verify rejection at every endpoint. Partial rotation stays closed.

Model effects with stable idempotency keys and explicit reconciliation.
Trace immutable history from a scoped cursor. Keep evidence outside the
writer's authority and check retention before accepting custody. Avoid
automatic deletions. Prefer explicit recovery over claiming exactly-once
external delivery. The cost is operator reconciliation during uncertainty.

CISO design review accepts isolated synthetic trials only. Trust roots and
fencing privileges stay outside workers. No risk exception. Head of Data
design review requires source, tenant, sequence and bounded retention
policy in custody checks. Archive administrators own holds and disposition.
No change to operational data retention or production authority.
