# Phase 6 initial code review

Code Reviewer · 2026-12-23 · G4 pass for the [initial controls](../plans/enterprise-hardening.md) against c5eb3cb, including the working tree enterprise access tests. README excluded.

## Findings

No blockers or major findings. Minor documentation follow-up at review time — add the stricter secure envelope Unicode rule to the Unreleased changelog and secure NATS guide before release.

## Scope and evidence

EH1 checks committed loss of a coordination grant, verifies failed writes and transfers leave state intact, and exercises the same login in another workspace. EH2 reconstructs the successor client and checks the exact version, actor and owner history after the prior owner's rejected update. EH3 validates decoded keys and strings recursively inside the existing error boundary. Both secure endpoints reject malformed nested data, and supplementary characters round-trip over mutual TLS. EH4 uses the existing physical standby test with independent fence, receipt and replay failures and a successful control.

Local PostgreSQL, dedicated loopback NATS and the replication drill enabled. Ran on Python 3.12 with the following command and result.

```text
python -m pytest tests/broker/test_secure_nats.py tests/durable/test_coordination.py tests/durable/test_readiness.py tests/durable/test_enterprise_access.py -q -o addopts= -rs --tb=short
........................................                                 [100%]
40 passed in 1.71s
```

pytest-asyncio warned about the unset default fixture loop scope. This run covers new transactions after revocation. In-flight work, active certificate revocation, independently protected audit storage and multi-host failover remain outside this sign-off.
