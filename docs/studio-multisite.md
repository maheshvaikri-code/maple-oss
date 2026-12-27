# Phase 24 • Multi-site recovery

Use this private exercise to answer two questions. Can another gateway finish a batch when one verified reply never reached the ledger? Can the recovered pool move again without accepting an old lease or losing credential history?

## Run the local exercise

Use an unprivileged POSIX account with Python 3.12, the durable extra, Git and PostgreSQL 17 server tools on PATH. Start at the checkout root with a trusted commit. This command creates temporary clusters on private Unix sockets. It accepts no existing database, SSH target or service credentials.

```sh
set -eu
lab=$(mktemp -d)
revision=$(git rev-parse HEAD)
digest=$(python -I tools/studio_artifact.py build "$revision" "$lab/source.tar")
python -I tools/studio_artifact.py verify "$lab/source.tar" "$digest" "$revision" "$lab/source"
(cd "$lab/source" && PYTHONPATH="$PWD" python -B -m tools.studio_multisite_drill)
```

Save the revision, digest and JSON output. Expect two lists of seven completed stages, 12 completed jobs at epoch 2 with one retry, then 12 completed jobs at epoch 3 with credential generation 2. The local supervisor simulates approval and removes its temporary cluster and witness files on exit. A digest checks byte equality. The operator must establish trust in the source and host tools separately.

## How a handoff works

```mermaid
sequenceDiagram
    participant A as Source gateway
    participant P as Writer
    participant W as Witness
    participant R as Replica
    participant B as Recovery gateway
    W->>W: Consume exercise ID under exclusive lock
    A->>P: Rotate credential and submit two batches
    A->>P: Settle five answers and reserve job six
    A-->>W: Exit after verifying the sixth answer
    P->>R: Replicate through frozen WAL position
    W->>R: Compare cluster, timeline and pool state
    W->>P: Stop writer and exclude original storage
    W->>W: Verify exclusion
    W->>R: Recheck replay and state
    alt All checks confirmed
        W->>R: Promote once
        W->>R: Verify writable descendant and state
        W->>B: Allow takeover after lease expiry
        B->>R: Reject stale settlement and retry once
        B->>R: Drain queue, replay batch keys and release
    else Any uncertainty
        W->>W: Stop and investigate
    end
```

The source and replacement run the same pinned Python archive in separate processes. The supervisor passes credentials by pipe. Fixed workers calculate squares. Repeating these computations is safe. A lost response from a payment or another external effect needs separate reconciliation.

The witness compares the PostgreSQL system identifier, timeline, durable settings, replay progress and a digest covering the ledger, credential history, events, batches, jobs and sequence configuration. PostgreSQL reserves sequence values in advance, so the comparison uses the WAL-reserved upper bound. After promotion the witness reads the immediate parent and fork position from timeline history. These checks require a privileged disposable database owner. Keep that access away from application users.

## Recovery boundaries

- The first local fence requires confirmed process exit and relocation of the stopped data directory. The same operating system account controls both. Production needs independent infrastructure enforcement.
- After promotion there is a window with one copy serving work. The drill stops this writer, copies the stopped cluster, starts a new synchronous standby and repeats the handoff on the drained pool. This rebuild requires downtime. The first writer remains retired.
- The [physical exercise](qa/studio-multisite.md) uses separate Linux hosts, a diskless guest and a Mac witness under the [site plan](plans/pool-site.md). The site wrapper and credentials stay outside the repository. No unattended regional switch, production availability guarantee or recovery time objective follows from this test.

## Interrupted exercise

Keep admissions closed. A missing completion record can mean the action occurred before the witness flushed its record. Even reopening can have partially succeeded. Isolate both sides, inspect the live timeline and reconcile receipts before any further action. Preserve the original claim in its trusted directory. Never retry a spent ID or restore an old writer over a newer timeline. Require a fresh decision and a new replica from the verified survivor. See [withdrawal](releases/studio-multisite.md) and [ADR 242](adr/242-studio-multisite.md).

## Physical preflight checklist

The local command above never starts the physical lab. For a separately authorized site run, follow the [site plan](plans/pool-site.md) and apply these checks before the monitored window.

1. Verify the guest kernel and the exact memory-backed boot image. Check PostgreSQL can set its session timezone to UTC. A minimal OS can boot and replicate while lacking named timezones.
2. Verify the private scratch mount, effective write access and mode 0700 working directory under the dynamic service identity. Keep the database on loopback. Use explicit host keys and verified TLS through the private tunnels.
3. Before freezing, verify the dependent durable receipts and close application logins. After gateway withdrawal, force a checkpoint in the lab, read the frozen state and confirm insert and flush positions agree. Abort if the WAL position changes after capture. Do not move the target forward during an attempted handoff.
4. Keep the claim in a durable private directory outside the disposable machines. Match the approved exercise to a unique VM, standby, code archive and controller. Pause and stop only that VM after independent checks of its scope, monitor peer, guest identity and absence of block devices. Verify process exit, launcher reaping, scope withdrawal and loss of the guest-only storage.
5. Require exact standby receipt, replay, cluster and pool parity again before promotion. After promotion verify the new timeline, policy and credential state, revoked login rejection and continuing exclusion of the original writer. Reconcile the old run, task and idempotency keys before concluding recovery.
