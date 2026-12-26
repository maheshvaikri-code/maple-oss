# G5 privacy review · Phase 9

**Pass for synthetic local qualification only.** Compliance Officer reviewed
`f7f8e00..d86ef3e` against the governance brief, plan and ADR 227. No blocking
privacy finding for this scope. No production or legal sign-off.

## Data flow and purpose

Security operations uses the evidence for access investigations. The policy
checks host grants and route labels in memory. The trusted assignment callback
receives tenant, subject, client, method, path and scope when review is required.
The host controls that callback. No new vendor, network exporter, dependency
or license change appears in the diff.

The dedicated SQLite file contains a keyed settings binding, sequence metadata,
decision time, policy version, outcome, classification, review flag and two
tenant-bound HMAC tags. The actor tag covers subject and client. The resource
tag covers method, path and scope. Neither tag is anonymous. No raw identity,
route, token, request body, key or callback exception enters the evidence rows.
The new runtime code emits no logs, metrics or traces. The report exposes only
counts and evidence status. Small groups can still disclose activity.

## Retention and verification

The synthetic journal test uses a 60-second window. It exercises expiry on
write, explicit maintenance and snapshot, including the exact cutoff, and
checks that capacity preserves live rows. Restart tests inspect file bytes
for synthetic identifiers and the key. The report test checks the complete
serialized result. Tests ran locally with the following command.

```sh
/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/security/test_governance_journal.py tests/security/test_governance_report.py tests/security/test_managed_policy.py
```

```text
........................                                                 [100%]
24 passed in 0.08s
```

Pytest also warned about the unset asyncio fixture loop scope.

Before real data use, the host privacy owner must document the processing
basis, approved storage locations and callback recipients, retention interval
and rights handling. Schedule and monitor idle maintenance, restrict snapshots
and reports, and enforce expiry for copies and backups. Local row expiry alone
does not establish physical erasure or deletion from external copies. No real
subject data, external backups or deployment controls were tested.
