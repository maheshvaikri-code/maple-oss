# Phase 9 · independent review

Base 8f68eab. Fresh G4 and G5 reviewers returned e945e78 to development and approved e823635 after additional local verification. See [qualification](../qa/observe-operations.md).

| Finding | Resolution |
|---|---|
| Major. Two principals could share a signing key | Check all configured producer keys for uniqueness, including across tenants. Pin them at startup. Reject rotation during service. |
| Major. Identical delivery after resolution reopened a ticket as wall time advanced | Use the timestamp of the newest contributing metric per alert. Verify replay, explicit scan and subsequent new evidence. |
| Medium. An inactivity timeout could allow a slow response to continue | Add a socket shutdown timer and check elapsed time after reading. |
| QA. Valid JSON with missing HTTP bytes could be accepted | Reject incomplete responses even if JSON decoding would succeed. |

Security confirmed no outgoing secret-pattern matches. No dependency change. QA reran independent probes. Evidence excerpts

```text
Ran 28 tests in 0.298s

OK
duplicate producer key
replay added 0
states ['resolved']
local Qwen request failed or invalid response missing bytes 10
```

Residual limitations include bearer possession as identity, trusted controller files, timestamp-based recurrence and a shared disk. No external release decision.

The project reviewer approved 6f8f585 for local handoff only. The additional restart probe stopped both collectors and reopened the same local state.

```text
restart replay 0 incidents 1
```

The three-host result is limited to e945e78. No production or remote release approval.
