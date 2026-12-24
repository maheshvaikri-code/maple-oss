# Code review of enterprise reconciliation

Code Reviewer · G4 · 2026-12-23 · Changes from `f3ec227` through `03aad7f`,
including the drill, operator guides and tests. Excluded the unrelated README edit.

Reviewed the [brief](../briefs/enterprise-reconciliation.md),
[plan](../plans/enterprise-reconciliation.md) and
[ADR-178](../adr/178-enterprise-reconciliation.md).

## Findings

| Severity | Location | Finding | Action | Status |
| --- | --- | --- | --- | --- |
| MINOR | docs/enterprise-reconciliation.md, incident lead checklist | A dotted cutover ID can pass receipt validation and then prevent sealing the corresponding audit batch. | Specify the shared subset `[A-Za-z0-9_-]{1,100}` before collecting evidence. | Resolved in 03aad7f, lines 31–34 |

I changed only the cutover in the documented receipt example, pinned those bytes
and checked the receipt parser and a single valid audit event for each ID.

```text
demo.1 receipts True
demo.1 audit INVALID_AUDIT
demo-1 receipts True
demo-1 audit True
```

## Scope and execution

I checked receipt and grant joins against the existing schema and client
validators, including JSON null replies, missing roles, duplicate inputs,
operator authorization and direct visibility. The cold-copy regression
distinguishes a matching historical snapshot from current independent evidence.
The audit verifier checks expected intervals across batches and applies holds
and the latest observation time to the entire batch. The drill requires specific
login refusals and positive shutdown evidence before promotion. I reran the
full selection after reviewing the final temporary path check. It restricts the
absolute path length and characters before replication configuration, and the
regression proves a quoted path is rejected before seeding. No installed
SQL or dependency changes appeared in the reviewed scope.

I used the local harness with a disposable PostgreSQL cluster and NATS on
loopback port 24821. The pytest output included a pytest-asyncio deprecation
warning for the unset fixture loop scope.

```console
$ python -m pytest tests/durable/test_reconcile.py tests/durable/test_audit.py tests/durable/test_identity_drill.py tests/durable/test_restore_evidence.py tests/durable/test_enterprise_recovery.py -q -o addopts= -rs --tb=short
......................                                                   [100%]
22 passed in 5.59s
```

## Verdict

G4 passes with one resolved documentation finding. No blockers or major findings.
Installed kit verification and full regression belong to G5. The local drill
does not establish independent site recovery.
