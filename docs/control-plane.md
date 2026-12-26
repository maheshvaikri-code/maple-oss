# Distributed enterprise governance

This internal implementation is for local qualification. No new supported public API is enabled. Use this design when several MAPLE enterprise listeners must enforce the
same rule set. Phase 9 remains the local option. The host owns tenant routing,
database provisioning, token verification, workflow isolation and backups.

~~~mermaid
flowchart LR
  O[Policy owner] -->|compare and publish| P[(Tenant PostgreSQL writer)]
  I[Trusted issuers] -->|certificate-bound JWT| A[Listener A]
  I -->|certificate-bound JWT| B[Listener B]
  A -->|read and acknowledge version| P
  B -->|read and acknowledge version| P
  A --> J[(Local journal A)]
  B --> K[(Local journal B)]
  P --> R[Retained counts by node]
~~~

## Trust and operations

1. Provision a fresh dedicated PostgreSQL database for one tenant on one
   authoritative writer. Use a private socket or a verified TLS connection.
   Keep database ownership and publication credentials off listener hosts.
   Disable public schema creation and untrusted database access. Do not run
   installation on each boot. Pin the tenant and database in deployment
   configuration. Never route an incoming tenant claim to database credentials.
2. Provision restricted login roles with no memberships or administrative
   privileges. Grant only the authority's runtime permissions. Keep the owner
   connection for controlled publication, aggregate reports and maintenance.
   The current policy includes personal identifiers and exact routes, so
   restrict database logs, dumps, replicas and backups accordingly.
3. Configure one tenant's trusted issuers and explicit identity bindings on
   each listener. Provision a local journal per node per the
   [Phase 9 guide](governance.md). Use an opaque node alias. Configure a
   shared authoritative reviewer lookup in the canonical identity namespace.
4. Test proposed rules with representative identities and assignments before
   publication. Include denied and expired grants. Review the diff against
   the expected version. A conflict requires reloading the active policy and
   repeating review. On a lost publish response, read the writer and compare
   the complete policy before any further change.
5. To revoke, publish the remaining grants and rules at the current version.
   Empty tuples deny everyone. To restore a prior policy, verify it again and
   publish its content against the latest version. Never decrement versions.
   Restore a database backup only behind stopped admissions. Reconcile every
   later policy change and fence the previous writer before resuming.

## Internal qualification example

Install the durable and security extras. The example assumes that the operator
provides two Database configurations pointing to the same empty, dedicated
database and that the runtime role already exists. Separate the owner steps
from listener setup in deployment. The publisher starts at zero only once.

~~~python
from time import time

from maple.security._authority import PolicyAuthority
from maple.security._distributed_policy import DistributedPolicy, simulate
from maple.security._federation import FederatedTokens
from maple.security.governance import Grant, Rule


def provision(owner_db, runtime_login):
    owner = PolicyAuthority(owner_db, tenant="one")
    owner.install(retention_seconds=86400, capacity=10000)
    owner.grant_runtime(runtime_login)
    grants = (Grant("reviewer", "console", "lead", "billing",
                    "restricted", int(time()) + 3600),)
    rules = (Rule("lead", "POST", ("v1", "approvals", "remote-approval", "decide"),
                  "approval:decide", "billing", "restricted"),)
    owner.publish(expected_version=0, grants=grants, rules=rules)
    return owner


def listener_inputs(runtime_db, journal, review, verifier):
    authority = PolicyAuthority(runtime_db, tenant="one")
    issuer = "https://issuer.example"
    tokens = FederatedTokens(
        tenant="one", audience="maple", issuers={issuer: verifier},
        bindings={(issuer, "employee", "external"): ("reviewer", "console")},
    )
    policy = DistributedPolicy(
        authority=authority, node="east", journal=journal, review=review
    )
    return tokens, policy
~~~

Pass the resulting tokens and policy to EnterpriseRunServer. Each verifier
must be an AccessTokens instance configured for that exact issuer, audience
and tenant. Rotate keys on the individual verifier. Use separate issuer-specific
revocation lookups because token IDs can overlap. Binding the same canonical
account to two external identities deliberately shares permissions. Audit such
aliases as privileged changes.

Call `simulate(identity, method, path, scope, tenant="one", grants=grants,
rules=rules, assignment=assignment)` with a synthetic canonical Identity and
an optional Review. It checks the proposal against the current clock and
returns a boolean. Invalid rule sets raise ValueError. It does not authenticate
tokens or contact live services. Never dispatch using a simulation result.

Read `owner.current()` for version, grants and rules. Use `owner.report()`
for retained allowed and denied counts grouped by node across versions.
Schedule `owner.maintain()` and `journal.maintain()` separately. Both limits
must be positive 32-bit integers for the central database. Use read committed
isolation. Each acknowledgement locks one tenant state row and counts retained
decisions. Benchmark the intended retention window before choosing capacity.

## Request ordering

~~~mermaid
sequenceDiagram
    participant L as Listener
    participant P as Policy writer
    participant H as Assignment provider
    participant J as Local journal
    L->>P: Read current grants, rules and version
    L->>H: Check independent reviewer when required
    L->>J: Record local policy decision
    L->>P: Acknowledge decision for that version
    P-->>L: Committed or refused
    L->>L: Recheck expiry before returning permission
~~~

The sequence shows final admission. A successful POST preflight does not
reserve access. The listener repeats verification and reads current policy
after body validation. A committed publication fences later acknowledgements
for the previous version. It cannot recall already admitted operations.
Disable a compromised issuer or token using the pinned verifier and its
issuer-specific active callback across every instance. Policy publication
does not rotate keys or distribute issuer bindings.

## Evidence boundaries

Local and central decisions can differ. A concurrent publication, lost commit
response, exhausted capacity or expiry during acknowledgement can prevent
dispatch after the local decision. Authentication failures do not enter the
policy. An unavailable authority can prevent any central evidence. Compare
both stores against listener telemetry and workflow receipts. Never infer
workflow completion or a human's choice from an allow count.

Restrict reports to operators and schedule maintenance on both stores even
while idle. Monitor retention lag, disk use, lock delays, authority failures
and divergence between local and central observations. Rate-limit upstream
and size both stores for denials as well as approvals. A node alias is supplied
by a trusted runtime. A compromised runtime can misattribute observations.
Counts are operational evidence with no guarantee of tamper resistance.
Policy checks require connectivity. Fail closed on partition, restore the
authority and reconcile evidence before resuming. No local fallback.

See [ADR 228](adr/228-control-plane.md) and the [qualification record](qa/control-plane.md).
