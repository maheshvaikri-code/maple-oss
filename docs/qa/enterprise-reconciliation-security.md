# Enterprise reconciliation security and privacy review

G5 · 2026-12-23 · Security Reviewer and Compliance Officer · **Pass for local synthetic use**

Reviewed the [brief](../briefs/enterprise-reconciliation.md), [plan](../plans/enterprise-reconciliation.md)
and [ADR-178](../adr/178-enterprise-reconciliation.md) against the changes from
`f3ec227` through `03aad7f`, including files initially untracked. The unrelated
README edit was excluded. No blocking findings or exceptions.

## Security

- E1 protects client receipts and policy against substitution and unauthorized
  comparisons. The parser bounds and pins the bytes, rejects duplicate fields
  and validates row types. SQL binds data and checks operator authority and
  direct visibility under the same read-only snapshot. Only discrepancy flags
  return. The trusted reader has broad SELECT rights. Isolate it and disable
  parameter logging as required by [the guide](../reconcile.md).
- E2 checks canonical bounded records, workspace, cutover, contiguous ranges
  and a separate digest. A stale register or incomplete observer can mask loss.
  The site must independently establish the latest interval and custody.
- E3 uses private sockets, random credentials and a restricted temporary root.
  The temporary function quotes identifiers and literals with PostgreSQL
  format directives. Commands use argument arrays and timeouts. The drill
  requires specific refusals and positive shutdown before promotion.
  Local shutdown proves nothing about another host's restart controls.
- A pattern scan for private keys, token prefixes, literal credentials and
  URL credentials found nine pre-existing examples and test sentinels in
  the tree. Manual inspection confirmed those fixtures. The outgoing patch
  scan printed `outgoing 0`. No dependency or license changes.

## Privacy

The synthetic lab uses temporary identities and receipts. Reconciliation
sends principal names, submission keys, identifiers, reply status and policy
to the selected database. Audit verification processes opaque actor, action,
target, outcome, sequence and time locally. No new third-party recipient,
persistent personal-data store or purge operation was introduced. Holds
override eligibility and the youngest event controls the interval. Archive
readback and preservation of the source were tested. Real-data use requires
site approval of purpose and basis, custody, location, logging, retention,
holds and deletion procedures for every copy. No production deletion path
or independent site was tested.

## Evidence

The disposable PostgreSQL harness used loopback NATS port 24822 and enabled
the live drill. Pytest also warned about the unset asyncio fixture loop scope.

```console
$ python -m pytest tests/durable/test_reconcile.py tests/durable/test_audit.py tests/durable/test_identity_drill.py tests/durable/test_restore_evidence.py tests/durable/test_enterprise_recovery.py -q -o addopts= -rs --tb=short
.....................                                                    [100%]
21 passed in 5.58s
$ pip-audit --local --progress-spinner off --timeout 5
No known vulnerabilities found
```

An initial log inspection probe accidentally intercepted the driver's nonce
generator and failed with `TypeError`. Scoping instrumentation to the drill
alone allowed comparison of both generated credentials against the shared
server log before temporary directory cleanup. The probe also checked for
provisioning statements.

```text
active write denied and session terminated
former writer stopped and admission refused
no generated password or provisioning SQL in server log
promoted peer verified both receipts and replacement login
```
