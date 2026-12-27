# Management Studio privacy review

**G5 sign-off for the disposable synthetic lab only.** [ROLE: Compliance Officer]
reviewed `824ab76..f30433b` against the [brief](../briefs/management-studio.md)
and [ADR 230](../adr/230-management-studio.md). No blocking finding within
that scope. Enterprise and startup profiles are enabled.

## Data and controls

- Authenticated authors and reviewers see tenant policy, grant subjects,
  rules, proposal IDs, author logins, status and exact review details for
  access administration. Workspace monitoring projects agent identifiers,
  capabilities, lease status, run identifiers, workflow and task names,
  assignments, stages, timestamps and states. The runtime query excludes
  payloads and idempotency keys. Tenant isolation assumes dedicated databases
  and restricted logins as specified in the operator guide.
- Studio serves local assets on loopback. API calls require matching Host,
  Origin and session key. Request logging is suppressed, errors are generic,
  responses specify no-store and no new analytics or trace sink was found.
  The launch terminal displays a secret and must remain private. Reloading
  clears page state. Stopping the process invalidates the key.
- Drafts remain in memory until submission. Published policy and proposals
  use existing stores. Offboarding removes active grants. Historical proposals
  expire separately and require owner maintenance. Tests exercised both
  offboarding and retention cleanup. No new durable personal data store.
- The JSON export includes generation time, scope and per-node decision
  counts. Node labels remain visible. Use opaque labels. Revoking the blob
  URL does not erase downloaded files. Restrict screenshots and exports to
  synthetic data and dispose of local copies after testing.
- No new runtime package or subprocessor for Studio data. Optional developer
  reference downloads request pinned public paths from GitHub. CI can
  provision PostgreSQL 17. Neither path transmits Studio records. No
  external provisioning or licensing approval was performed here.

The lab requires no real personal records. Site deployment, real operator
identifiers, lawful basis, backup retention and erasure of external copies
are outside this sign-off. No production or legal assurance is implied.

## Local evidence

Run against the disposable lab at `f30433b`. Both invocations also emitted
the pytest-asyncio warning about unset default fixture loop scope.

```text
$ python -m pytest -o addopts= -q tests/test_management_studio.py tests/durable/test_studio_data.py
........                                                                 [100%]
8 passed in 0.56s
$ python -m pytest -o addopts= -q tests/durable/test_policy_changes.py::test_expiry_and_cleanup tests/durable/test_policy_authority.py::test_runtime_privileges_and_retention
..                                                                       [100%]
2 passed in 0.21s
```
