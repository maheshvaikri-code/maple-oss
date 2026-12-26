# Enterprise governance

Use this opt-in policy with EnterpriseRunServer when a host can supply trusted
route classifications, verified identities and an authoritative human assignment
service. Existing listeners keep their current policies. The host owns tenant
provisioning and must bind the token verifier, policy, journal, workflow registry
and underlying stores to the same tenant. Never select these from request data.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Enterprise listener
    participant P as Managed policy
    participant H as Assignment service
    participant J as Tenant journal
    C->>S: POST with client certificate and access token
    S->>P: Verified identity, route and scope
    P->>H: Check current independent reviewer
    P-->>S: Preflight result
    S->>S: Validate body and recheck credentials
    S->>P: Re-evaluate for admission
    P->>H: Recheck assignment
    P->>J: Commit policy decision
    J-->>P: Acknowledge
    P-->>S: Permit only on successful checks
    S-->>C: Dispatch result or refusal
~~~

## Configure one tenant

With the security extra installed, inject a stable random secret from the host
secret manager and a file path in a private local directory. Use at least 32 key bytes. The constructor creates a missing file. On restart, check that the expected file exists before opening it and stop on unexplained loss. Reopen with the same tenant, key, retention and capacity. Use an opaque
filename. Choose the retention interval and capacity under your own data policy.
The example allows one assigned reviewer to decide a specific request.

~~~python
from time import time

from maple.security.governance import AuditJournal, Grant, ManagedPolicy, Rule, control_report


def configure(path, key, lookup_review):
    journal = AuditJournal(
        path, tenant="one", key=key, retention_seconds=86400, capacity=10000
    )
    policy = ManagedPolicy(
        tenant="one",
        version=1,
        grants=(Grant("reviewer", "console", "approver", "billing",
                      "confidential", int(time()) + 3600),),
        rules=(Rule("approver", "POST", ("v1", "approvals", "remote-approval", "decide"),
                    "approval:decide", "billing", "confidential"),),
        review=lookup_review,
        journal=journal,
    )
    return policy, journal
~~~

Pass the policy as the server's existing `policy` argument. The callback takes
a Permission and returns the current Review for that tenant and resource, or
None if unavailable. Bound its latency. The reviewer must differ from the
submitter and executor. The human still chooses the outcome. This example
grants no listing, health or other access.

The host assigns a role and purpose to the subject and client together. Match
both to the exact operation. Clearance ascends from public to internal,
confidential and restricted. Classify for the most sensitive data reachable
through that operation. A purpose is an administrative restriction on a grant.
The policy cannot infer an actor's intent or inspect a response for personal data.

For emergency revocation use `policy.replace(version=2, grants=(), rules=())`
when the current version is 1. Persist the desired configuration outside the
process and provision every instance from the latest version before serving.
Replacement does not cancel work already dispatched. To roll back a rule, issue
the previously reviewed configuration at a higher version. If state is uncertain,
stop admission until operators reconcile versions.

## Operate and interpret evidence

* Run `journal.maintain()` on a schedule within the allowed cleanup delay and
  monitor failures. It returns the number of expired rows removed. Apply separate
  expiry and access controls to filesystem copies and backups. Logical expiry
  does not guarantee physical erasure.
* Size capacity for peak allowed and denied decisions across the retention
  window. Alert before exhaustion. Apply upstream rate limits so repeated
  denials cannot consume all space. A failed write blocks admission. Investigate
  disk, lock, key and settings errors without disabling the policy or discarding
  unexpired evidence.
* Use `control_report(journal)` for a JSON-compatible summary. Restrict even
  aggregates to authorized operators because small groups can reveal activity.
  Reserve `journal.snapshot()` for restricted investigations. Pseudonyms are
  linkable. Keep the key separate from backups and retain it for their lifetime.
* Successful preflight produces no admission record. Authentication failures,
  requests rejected outside policy, unavailable storage and other listeners can
  leave no evidence here. Compare listener and workflow records separately.
  A recorded allow means the policy authorized the operation. It cannot prove
  dispatch, acceptance by the human or workflow success. Empty evidence and
  passing tests cannot establish regulatory compliance.

See the [decision](adr/227-governance.md) and [qualification record](qa/governance.md).
