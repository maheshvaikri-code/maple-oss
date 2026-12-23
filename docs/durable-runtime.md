# Recover a ticket after a worker crash

MAPLE runs locally by default. The optional durable runtime lets separate
Python workers share a PostgreSQL authority. A client can go offline and
return with its receipt. The synthetic ticket service uses SQLite so you
can count external calls independently. See [verification and limits](qa/durable-runtime.md).

For a self-contained recovery check, [MAPLE Harness](harness.md) can
create a disposable cluster and run both ticket policies. It can also
inspect a receipt on a separately configured authority.

## Try it locally

Use Python 3.11+ and a **dedicated disposable** PostgreSQL 17 database.
From this checkout install `python -m pip install -e '.[durable]'` in a
virtual environment. Alternatively install the local wheel with its
`[durable]` extra and copy examples/durable_ticket.py into an examples directory
away from the source tree to exercise the installed wheel. The base installation has no database requirement.

In a private lab use a Unix socket inside a directory owned by your account
with mode 0700. Set MAPLE_PG_SOCKET to the absolute path to the actual
socket file, MAPLE_PG_DATABASE to the database name and MAPLE_PG_USER to
the schema owner. Provision three separate unprivileged PostgreSQL LOGIN
roles named maple_test_client, maple_test_worker and maple_test_approver.
The commands below assume a lab where the OS user can select those logins
on the private socket. Anyone able to reach a trust socket can impersonate
a login. Never use trust authentication across hosts.

For TCP omit MAPLE_PG_SOCKET. Set MAPLE_PG_HOST to the certificate hostname,
MAPLE_PG_PORT if different from 5432, MAPLE_PG_CA for a private CA and
inject each login's MAPLE_PG_PASSWORD through the host secret manager.
Require TLS and SCRAM at PostgreSQL. Use a dedicated schema owner and a
different login per principal. Deny application roles table access, schema
creation and privileged memberships. Keep fsync, full_page_writes and
synchronous_commit enabled. Pooling must preserve session_user per client.

### Install and pin the workflow

Run the following as the owner on the private lab. Installation is explicit
and transactional. Remove --apply to preview a grant or definition.

```sh
maple durable install
maple durable check
maple durable --workspace lab grant maple_test_client submitter --apply
maple durable --workspace lab grant maple_test_worker worker --capability ticket@1 --apply
maple durable --workspace lab grant maple_test_approver approver --apply
steps='[[{"name":"classify","policy":"pure"}],[{"name":"post","policy":"keyed","approval":true}]]'
maple durable --workspace lab define ticket 1 --steps "$steps" --apply
```

### Submit, approve, crash and recover

Run from a directory containing examples/durable_ticket.py. Use a fresh
lab and one ledger shared by the two worker processes. For a real review,
inspect the approved definition, trusted input record and task ID before
approving. The history omits the payload and free-text reasons.

```sh
ledger=$(mktemp)
receipt=$(MAPLE_PG_USER=maple_test_client python -m examples.durable_ticket submit demo-1)
rid=$(echo "$receipt" | python -c 'import json,sys; print(json.load(sys.stdin)["run_id"])')
MAPLE_PG_USER=maple_test_worker python -m examples.durable_ticket work "$ledger"
MAPLE_PG_USER=maple_test_approver maple durable --workspace lab inspect "$rid"
```

The new ticket should show awaiting_approval at revision 5. Stop if it
differs. Applying a decision to an old revision fails with STALE_REVISION.

```sh
MAPLE_PG_USER=maple_test_approver maple durable --workspace lab approve "$rid" --revision 5 --reason reviewed --apply
MAPLE_PG_USER=maple_test_worker python -m examples.durable_ticket work "$ledger" --crash || test "$?" = 86
sleep 2
MAPLE_PG_USER=maple_test_worker python -m examples.durable_ticket work "$ledger"
MAPLE_PG_USER=maple_test_client maple durable --workspace lab result "$rid"
python -c 'import sqlite3,sys; db=sqlite3.connect(sys.argv[1]); print(db.execute("select (select count(*) from calls), count(*) from updates").fetchone())' "$ledger"
```

Expect `{"post": 1}` and `(2, 1)`. The first worker exited after committing
to SQLite. A replacement supplied the same effect key and recovered the
same update ID. Repeating submit with demo-1 retrieves the same receipt.

## Upgrade the pilot before submitting

Drain writers, preserve a consistent backup, then run `maple durable install`
as the original schema owner with the new wheel. Upgrade all clients and
workers. The schema stays in maple_v1. An earlier installation may still
report version 1 without the replay safeguard. A new submission against
that schema returns SCHEMA_UPGRADE_REQUIRED. Inspect the
[upgrade rehearsal](qa/durable-upgrade.md) before restarting workers.

When a synchronous commit wait is interrupted, PostgreSQL may retain the
row locally while replication remains unconfirmed. COMMIT_UNCONFIRMED
means the outcome is unknown. Keep the original identity, key, workflow
version and input. Restore replication on the same authority, then resubmit
that exact request. Even a replay now writes a WAL record and waits under
the configured PostgreSQL commit policy. Revision and history stay unchanged.
Do not infer a successful remote flush from a local status read. For a
decision or handler completion, inspect history and reconcile provider
evidence before taking any further action. No replica guarantee exists
unless the operator configured synchronous replication. See the
[commit interruption drill](qa/durable-commit-loss.md).

## Application contract

Import Database, DurableClient, DurableWorker, DurableError and Registry
from maple.durable. See the [Python signatures](plans/durable-contract.md)
and [worker example](../examples/durable_ticket.py). Configure the owner
once with Database.install(), grant() and define(). Run each application
under its own login via Database.from_env().

* A client submits a key of 1–200 characters, workflow, version, JSON input
  and the exact approved plan. A lost response is ambiguous. Resubmit the
  identical request under the same login and workspace. Changed input returns
  IDEMPOTENCY_CONFLICT. A conflicting definition returns VERSION_CONFLICT.
  A missing deployment or changed policy returns PLAN_MISMATCH.
* A workspace accepts 10,000 unfinished runs by default, including approval
  and reconciliation waits. The owner can adjust maple_v1.capacity.max_active.
  OVERLOADED refuses new work. Back off with jitter and keep the same key.
  Receipt lookups remain available. This limit does not cap retained history.
* Define up to 64 consecutive groups with up to 16 parallel pure actions.
  Single-action groups can require approval or produce external effects.
  delay_seconds is relative to stage creation and capped at seven days.
  Use UTF-8 JSON with string keys, finite numbers and no NUL. Each payload,
  plan and step result is limited to 64 KiB, including database normalization.
  Payloads and results are limited to 32 nesting levels. Keep secrets out.
* Workers declare workflow@version, one local callable per action and a
  unique agent ID. Each run_once processes at most one attempt. A handler
  receives payload, the previous group's results and a stable task ID.
  Return JSON. Set provider deadlines inside handlers. Pin deployed code
  and model configuration to the version. Changes need a new version.
  Registry.discover lists live, authorized agents by capability. A listing
  confers no claim. A worker renews its registration even when idle.
* Pure work may repeat. Keyed work requires atomic provider deduplication
  lasting longer than the five-minute retry window plus maximum request
  delay, pauses and clock uncertainty. Use opaque if this cannot be guaranteed.
  Three claims maximum. A handler error delays safe retries with jitter.
  An expired lease permits takeover. An uncertain opaque call stops immediately
  on error or on the next compatible recovery poll after expiry.
  Database ownership cannot fence an already issued external call.
* Run status includes revision and next_action. History orders events by
  revision. Result returns the last group's outputs only after success.
  The synthetic CLI supports echo@1 for submit and worker. Custom workflows
  use Python. CLI errors exit 1 for durable failures or 2 for invalid arguments.
  Do not put secrets in CLI arguments, previews, outputs or reasons.

## Operator runbook

1. Grant a dedicated operator login the operator role. Run
   `maple durable --workspace lab stats` or register client.get_statistics
   with MetricsRegistry. Page on unresolved_effects above zero. Investigate
   oldest_eligible_seconds above 30 over two polls or expired_leases persisting
   beyond two lease periods. Check live_agents, capability, version and
   database access. Review oldest_approval_seconds with the approver.
   retry_exhausted combines retained failed runs and currently unresolved
   keyed tasks exhausted at three attempts. It can decrease after resolution.
2. Use inspect with a run ID. For decisions pass --revision and --reason.
   Preview first, then add --apply. A different login approves a guarded step
   for 15 minutes. Revoke before dispatch. Cancel stops future claims. A
   cancellation during external work may still require reconciliation.
3. On needs_reconciliation, quiesce prior callers and match the task ID
   with provider evidence. Only for confirmed success use resolve with
   --output containing the verified JSON result. Record the evidence reference
   in the reason. If unknown or absent leave the run paused. Never make a
   second external call solely because the first result is missing.
4. Send SIGTERM to the CLI worker to drain. Wait for the active handler to
   finish. Restart a failed worker with a fresh agent ID. During database
   loss stop new submissions or retry by identical key after recovery.
   Core NATS is optional and has no role in durable admission or scheduling.
5. Before upgrades, drain all workers, preserve a consistent backup and
   test the install on a separate copy. Keep restored storage isolated from
   workers until receipts, approvals and provider effects have been
   reconciled independently. Roll back by keeping dispatch stopped and using
   the prior code against its compatible database. Do not overwrite later
   accepted receipts. See the [cold restore drill](qa/durable-restore.md).

For worker-local counters call `registry.register("durable_worker", worker.get_statistics)`
on the process's MetricsRegistry. These observations include claim latency,
abandoned leases, stale owner refusals and expiry-to-recovery timing.
See [metric definitions and timing limits](qa/durable-metrics.md).

## Database and worker loss

Run the [standby promotion drill](qa/durable-replication.md) and
[worker isolation drill](qa/durable-partition.md) in a checkout using an
unprivileged account. Both create fresh private clusters and stop them on exit.

During a primary outage, stop dispatch and keep submission keys. Have the
database operator establish a single writable authority and fence the old
writer before promotion. An unreachable endpoint alone cannot establish
that the old writer has stopped. Confirm replication health, compare accepted
receipts with the independent ledger, and verify uncertain provider outcomes.
Keep dispatch stopped on any mismatch. Reconfigure each client and worker
to the verified endpoint, check schema and grants, restore required
replication protection and resume with a small workload. MAPLE does not
elect a primary or automatically switch endpoints.

This pilot targets synthetic workloads in one organization. Do not rely on
it for host-loss failover or arbitrary code isolation. Operators must define
retention, deletion, backup and identity rotation before admitting real data.
Legacy Agent messaging, local checkpoints and NATS policy restrictions are
unchanged. Existing jobs stay on their original backend.
