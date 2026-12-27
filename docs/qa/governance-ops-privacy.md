# G5 privacy review · Governance operations

**Pass for the synthetic scope of Phase 11.** Compliance Officer, 2026-12-26.
Reviewed `945838c..e010fde` against the brief, plan and ADR 229. No blocking
privacy finding for the disposable labs. No dependency or license change.

## Data and retention

Security operations uses the tenant writer for access control and independent
review. The operator table associates a PostgreSQL role OID with review
privilege. Each proposal stores its UUID, author login and OID, reviewer
login and decision when closed, base version, expiry and full grants and
rules. Grants link subject and client IDs to role, purpose, clearance and
expiry. Rules describe permitted operations. The issuer retains key custody.

Proposal access expires 86,400 seconds after creation by default. Owner
maintenance deletes expired rows across statuses. The test forced expiry
of a pending proposal, verified that inspection and approval failed, and
checked the owner deletion count. Approved offboarding removed both grants
from live policy and the running node denied access. Grant expiry alone
leaves the record in policy until a reviewed update removes it.

## Disclosure boundaries

Snapshot, diff and inspection expose sensitive records on the operator
terminal. Operational errors are generic. Dashboard output retains node
labels, decision totals, version, drift and expired grant count. Use opaque
node labels and restrict even small aggregates. Recovery emits summary data.
No added application analytics or trace sink was found. The site report
describes synthetic sequence numbers and decision bits over SSH with
policy storage on the Mac. This review did not repeat the remote trial.

Before using real identities, have the site owner record processing grounds
and residency, schedule and verify cleanup, and test deletion across operator
mappings, historical copies, journals, backups and independently held files.
Proposal cleanup does not cover these stores. The offboard argument can
appear in process listings, shell history and command audits. Use synthetic
IDs in shared labs and keep identifiable values out of command logs.
No production data processing or regulatory determination is approved here.

## Local verification

Ran the following against disposable PostgreSQL. Full regression is separate.

~~~sh
python -m pytest -q -m "durable or not durable" tests/durable/test_policy_changes.py tests/security/test_policy_watch.py tests/durable/test_governance_console.py
~~~

~~~text
============================== 36 passed in 4.17s ==============================
~~~
