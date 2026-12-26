# Guarded workflows · Phase 8 operator guide

This is a private, single-host qualification for Python 3.12, PostgreSQL 17 and synthetic data. The [report](qa/graph-qualification.md) records worker contention, upgrade and rollback evidence. Use [Graph Designer](graph-designer.md) for local review and [guarded execution](distributed-guardrails.md) for the PostgreSQL worker contract. Saving a Designer snapshot never deploys a plan or authorizes a payment.

## Reproduce the upgrade

Use an unprivileged development account and a checkout with the branch base available. Activate the Python test environment with PostgreSQL support. Put initdb and pg_ctl on PATH. Keep Python assertions enabled. No running database is needed.

```sh
git cat-file -e 7783d26de0cd3257d7e6c7c3f82d961260773118^{commit}
bash tests/durable/qualify_upgrade.sh
```

The driver extracts the baseline from Git, creates a private temporary directory and starts a socket-only cluster with disposable logins. The baseline queues a pure task. The candidate installs twice, processes an invoice with a separate reviewer, retires that plan and records its status. The earlier client then resubmits the original request and finishes the pending task. The current inspector compares the saved status and checks that a new submission is refused. Require all four stages and a zero exit. A printed stop message alone does not establish success.

The script stops the server and prints the retained lab path. Treat the directory as private evidence. It includes the temporary database and synthetic receipts. On interruption check the exact lab with `pg_ctl -D "$lab/data" status` after setting `lab` to its printed path. If still running, stop only that instance with `pg_ctl -D "$lab/data" -m fast -w stop`. Follow approved retention and disposal procedures. Do not reuse these trust-authenticated test settings on a network.

## Upgrade sequence for a private trial

1. Inventory the baseline commit, active plan versions, pending and leased run IDs, approval requests and external intent references. Confirm an operator can inspect both versions. Preserve an access-controlled backup. Stop admission if the inventory or backup is incomplete.
2. Keep existing legacy queues separate. Run `Database.install()` as the dedicated schema owner. Verify owner identity and successful transaction completion. Reissue narrowly scoped grants for the new function to the intended logins. Keep owner credentials away from application workers.
3. Define the immutable graph, policy and effect set under a fresh capability version. Record the handler deployment revision separately. Use distinct submitter, reviewer and worker identities. Register only workers with matching handlers. Deny access if the pinned definition or role is uncertain.
4. Run the synthetic invoice from the distributed guide. Check the checkpoint before approving. Confirm a single consume event, a completed status and the expected synthetic receipt. Inspect Observe using opaque correlation IDs. Stop on missing evidence, duplicate effects, lease failures or unexpected state.
5. Exercise the race test only against a dedicated disposable test cluster. Set MAPLE_TEST_POSTGRES=1 and the lab socket, database and owner variables as described by the durable test fixture. Never use a shared application database. The suite installs schema objects and creates logins.

```sh
python -m pytest -o addopts= -q tests/durable/test_guard_processes.py
```

## Rollback and reconciliation

```mermaid
flowchart TD
    Pause[Pause new guarded submissions] --> Inspect[Inventory runs and holders]
    Inspect --> Intent{Uncertain intent?}
    Intent -->|Yes| Fence[Fence the original worker]
    Fence --> Evidence[Investigate external evidence]
    Evidence --> Resolve[Operator reconciliation]
    Intent -->|No| Drain[Drain known work with pinned handlers]
    Resolve --> Check{All runs accounted for?}
    Drain --> Check
    Check -->|No| Hold[Hold rollback and escalate]
    Check -->|Yes| Retire[Retire guarded capability]
    Retire --> Old[Restore previous clients for legacy work]
    Old --> Verify[Compare receipts and guarded history]
```

Pause admission before retiring a plan. Revocation blocks progress and cannot cancel an action already dispatched. Keep compatible operators available. For an expired intent use `plan.sweep`, verify independent fencing and collect evidence before `plan.resolve`. A resolved run has no automatic success claim. Never automatically replay an ambiguous effect or issue a replacement run ID after a lost acknowledgement. If immediate containment requires retirement before drain, quarantine unfinished runs for investigation.

Restore the earlier client only for its existing unguarded workloads. Retain the upgraded schema, audit events and plan pins. Avoid an older bootstrap or database rewind. Confirm the same legacy request returns its original receipt, the guarded snapshot remains intact and a retired version refuses new work. Keep admissions closed if any comparison fails.

## Limits

Two competing processes used one worker login with separate agent registrations. They shared a PostgreSQL authority on one host. The observed single dispatch concerns this fixture. External systems require their own idempotency, fencing and evidence. The [privacy review](reviews/graph-qualification-compliance.md) restricts this trial to synthetic data. No cross-host, long-soak, physical device, screen reader or regulatory certification claim follows from this exercise.
