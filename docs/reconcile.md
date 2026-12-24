# Check independent receipts and workspace access

A backup and its [snapshot manifest](restore-evidence.md) can agree even
after losing newer work. Before recovery, collect receipts from clients
and the exact workspace grant list from the independent identity owner.
Never reconstruct those inputs from the target. Use a separate custodian
to pin the lowercase SHA-256 of each exact batch alongside the source
identity, workspace, cutover ID, policy revision and expected batch list.
Protect submission keys and principals in transit, storage and database
logs. Disable parameter logging for these reads.

## Version 1 batch

This example shows every required field. Replace the sample IDs with
actual acknowledgements and use a complete policy including the reader.

```json
{
  "version": 1,
  "workspace": "demo",
  "cutover": "demo-1",
  "runs": [
    {"run_id": "29becf93-7d96-4579-a17a-804ec9d69afd", "principal": "client", "submission_key": "k"}
  ],
  "mail": [
    {"request_id": "0d64ab09-51e9-4c7b-b1ed-c8b59c437487", "sender": "client", "submission_key": "m", "recipient": "agent", "replied": true}
  ],
  "grants": [
    {"principal": "reader", "role": "operator", "capability": "", "login": true},
    {"principal": "client", "role": "submitter", "capability": "", "login": true},
    {"principal": "client", "role": "worker", "capability": "continuity_mail", "login": true},
    {"principal": "agent", "role": "worker", "capability": "continuity_mail", "login": true}
  ]
}
```

Use UTF-8 JSON up to 1 MiB, at most 4,096 rows per array. Omitted,
duplicate or unknown fields are invalid. Include both receipt arrays
and at least one receipt overall. An empty array supplies no evidence for
that type. Split larger receipt sets across independently pinned batches,
each with the same complete nonempty policy. Stop if the policy cannot fit.

- Workspace matches `[A-Za-z0-9_-]{1,100}`. Cutover and mail keys match
  `[A-Za-z0-9_.:-]{1,128}`. Run keys are nonblank PostgreSQL text up to
  200 characters. Preserve the exact key from submission.
- Record lowercase canonical UUIDv4 IDs from successful submissions. Within
  each type deduplicate retries by ID and by principal or sender plus key.
  Resolve conflicts before pinning. Sender and recipient must differ.
  Set `replied` to true for acknowledged replies, including JSON null.
- Login names match `[a-z_][a-z0-9_]{0,62}`. Use one boolean `login`
  value per principal reflecting expected PostgreSQL LOGIN status.
  Each principal, role and capability combination occurs once. Worker
  capabilities match `[A-Za-z0-9_@.-]{1,160}`. Operator, submitter and
  approver capabilities are empty strings.

## Compare with the fenced target

Independently verify the target and fence writers, workers and identity
changes through all checks. Use a trusted recovery login with the workspace
operator grant, schema usage, execution of `maple_v1.allowed`, visibility of
`pg_catalog.pg_roles` and full SELECT access on `maple_v1.runs`,
`maple_v1.mail_requests` and `maple_v1.grants`. Install Exchange even for a
run-only check. Direct access exposes other workspaces. Keep this login
separate from applications.

Set the MAPLE database environment for the target and obtain
`EXPECTED_SHA256` from the independent record for this specific cutover
and batch. A stale batch with its old pin can pass. The function checks
the workspace and pinned bytes, leaving cutover selection and completeness
to the operator.

```python
import os

from maple.durable.db import Database
from maple.durable.reconcile import reconcile

with open("demo-1.json", "rb") as stream:
    reference = stream.read(1048577)
changed = reconcile(
    Database.from_env(), "demo", reference,
    expected_sha256=os.environ["EXPECTED_SHA256"],
)
if changed:
    raise SystemExit("Keep fenced. Review " + ", ".join(changed))
```

Each call uses one repeatable-read, read-only snapshot. Stop on any
exception, including `DurableError` for invalid evidence, denied access
or database failure. A nonempty tuple lists differences in sorted order.
`runs` and `mail` flag missing or mismatched receipt identities. `replies`
flags an acknowledged reply without a matching answered request.
Extra receipts and later replies are allowed. `grants` flags any extra or
missing permission, missing login role or changed LOGIN flag.

An empty tuple confirms only these comparisons. It cannot establish payload
or reply contents, effective privileges, account continuity, independent
fencing or external effects. Keep workers stopped until every batch,
manifest, audit record and recovery prerequisite has been checked and
the operator authorizes resumption.
