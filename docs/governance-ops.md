# Enterprise governance operations

Internal terminal console for a dedicated tenant database. Use the repository
checkout with the durable extra and Python 3.11 or later. The approval workflow
applies to policy changes. Existing independent human review of workflow
actions remains in force. All examples use synthetic data.

~~~mermaid
flowchart LR
    A[Author login] -->|Propose against version| P[(Immutable proposal)]
    P -->|Inspect exact changes| R[Reviewer login]
    R -->|Reject| C[Closed]
    R -->|Approve once| W[(Tenant policy writer)]
    W -->|Live check| L[Enterprise listeners]
    W --> D[Operator dashboard]
    B[Independent baseline] --> D
~~~

## Provision once

Complete [Phase 10 provisioning](control-plane.md) with a positive policy
version. The database owner can bootstrap version 1 with empty grant and
rule tuples. A trusted operator provisions two different restricted PostgreSQL
logins for two different people. Use the owner connection only in a controlled
administration process. Restrict database access to authorized hosts. Use an
authenticated private socket or verified TLS and a secret provider. The local
trust-authenticated test cluster is only suitable for isolated synthetic tests.

~~~python
from maple.security._policy_changes import PolicyChanges

changes = PolicyChanges(owner_db, tenant="one")
changes.install(retention_seconds=86400)
changes.assign("policy_author", reviewer=False)
changes.assign("policy_reviewer", reviewer=True)
~~~

Set the existing MAPLE_PG_DATABASE and MAPLE_PG_USER plus MAPLE_PG_SOCKET
or the verified network settings for each operator separately. Never share
a login, multiplex identities through one database role or use a listener
account for policy edits. Assignments are keyed to PostgreSQL role identity.
When removing an operator, disable login, end active sessions and have the
database owner revoke privileges and reconcile their pending proposals.
Reserve direct owner publication for bootstrap and controlled recovery.

## Author a change

Console output from snapshot, diff and inspect contains sensitive policy
data. Use a fresh private directory and protected terminal. Avoid shared
logs and shell history for identifiers. No terminal colors or pointer
interactions are required. Run from the checkout with this helper.

~~~sh
umask 077
governance() { python -m tools.governance_console --tenant one --json "$@"; }
governance snapshot > draft.json
~~~

Edit the local draft. Preserve the tenant and current base version. Every
grant binds one canonical subject, client, role, purpose, clearance and Unix
expiry. Every rule binds one exact operation. For example, to grant read
access to a single assigned role on the health endpoint at version 1, use
the following shape and set the real expiry according to operator policy.

~~~json
{
  "tenant": "one",
  "version": 1,
  "grants": [
    {"subject":"monitor","client_id":"console","role":"reader",
     "purpose":"ops","clearance":"internal","expires_at":1893456000}
  ],
  "rules": [
    {"role":"reader","method":"GET","path":["healthz"],
     "scope":"health:read","purpose":"ops","classification":"internal"}
  ]
}
~~~

~~~sh
governance diff draft.json
governance propose draft.json
~~~

Keep the returned change ID. A proposal has no effect on admission until a
different reviewer approves it. For changed responsibilities replace all
affected grants in one proposal. To propose removal across all clients use
`governance offboard monitor`. Command arguments can appear in process listings and shell history. Use
the offboard shortcut only with non-sensitive aliases. For sensitive IDs,
remove the affected grants in a protected JSON draft and submit the file
through diff and propose. Remove external issuer bindings and revoke
tokens at the provider separately. Remove expired grants through the same
review process. Expired grants already fail live evaluation.

## Review

Run as the independent reviewer. Obtain the exact ID from the author through
an approved channel. Inspect the full proposal, additions, removals and base
version. Use the returned confirmation only for that proposal. Choose one
decision. The confirmation identifies the reviewed data. Authentication
comes from the database session.

~~~sh
governance inspect "$change"
governance approve "$change" --confirm "$confirmation"
~~~

For rejection use `governance reject "$change" --confirm "$confirmation"`.
If the base changed, retrieve the new snapshot and repeat review. If a
connection failed during decision, inspect status and current content before
retrying. Already admitted work may finish. Recover a prior policy by
proposing the reviewed prior content at the latest base version.

## Dashboard and automated checks

Have the trusted owner retain a separate approved JSON baseline with the
published version. Protect the file and its parent from modification by
the monitored system. Never regenerate it from live data during a check.
Run the following command as the trusted reporting operator with access
to authority reports. Keep owner credentials separate from listener and
approval logins.

~~~sh
governance dashboard approved.json --samples 60
~~~

Each sample prints the observed version, drift flag, expired grant count
and retained allow and deny counts by node. The checks compare the entire
policy including order and version. Policy and counts are separate reads.
Empty counts mean no retained observations. Automatic checks load the
baseline once, wait one second between samples and stop at first drift.
Run again through the host scheduler for continuous monitoring. Protect
even the aggregate output because small groups can reveal activity.

| Exit | Operator action |
|---|---|
| 0 | Requested operation completed. Examine expired grants and counts separately. |
| 1 | Check credentials, storage, snapshot format and current state before retrying. |
| 2 | Correct command usage. Run the command with --help. |
| 3 | Investigate unexpected publication, reordering or version mismatch. Preserve evidence. |

No drift does not imply regulatory compliance or that every node is online.
Inspect grant expiry, issuer mapping and key configuration independently.
The tool does not automatically change a live policy when it detects drift.

## Retention and recovery

The file reader accepts up to 1 MiB of UTF-8 JSON with exact fields and no
duplicates. The database separately caps normalized grant and rule JSON
at 1 MiB. Keep policies comfortably below both limits. Use positive Unix
expiries of at most 19 digits. The proposal retention clock starts on creation.
Both pending and closed records expire. Schedule owner calls to
`changes.maintain()` alongside central and local journal maintenance. Protect
and expire copies of review output, proposals, operator identities and backups
under the applicable site policy. Limit draft volume and monitor storage.

Run `python -m tools.governance_recovery` as a non-root operator with local
PostgreSQL 17 tools and the durable extra in a disposable environment. It
starts its own private writer and standby, checks replication and revocation,
stops the lab writer and verifies retained decisions and admissions after
promotion. It does not automate production failover. After real writer loss
stop admission, independently fence the previous writer, verify policy,
operator privileges, proposals and decisions against external records, and
reconcile every ambiguous decision before resuming.

[Design](adr/229-governance-ops.md) · [Verification](qa/governance-ops.md) ·
[Cross-host measurements](qa/governance-ops-site.md)
