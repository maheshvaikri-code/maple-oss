# Disaster recovery and high availability rehearsal

Use this check before changing a worker release or a recovery procedure. It exercises six failure and recovery scenarios with synthetic work on a single host. The command creates its own PostgreSQL authorities. It has no production target or promotion option.

## Run the qualification

Use a trusted full checkout with Git, tar, Bash, Python 3.12 with the durable dependencies and PostgreSQL 17 binaries on PATH. Run from the repository root as an unprivileged user on a POSIX host. Use a private, disposable test environment with free space for several PostgreSQL copies. The worker and client comparison requires Git object 7783d26de0cd3257d7e6c7c3f82d961260773118. A shallow clone or installed wheel alone is insufficient.

```sh
python -m tools.recovery_assurance
```

A successful run exits zero and emits a JSON report with profile `maple.recovery/1`. The durable CI job also runs the independent replication, uncertain synchronous commit and fleet checks. A stage exception, missing counter, wrong count, noninteger measurement or missed deadline fails the aggregate. On failure, read the stage and reason on standard error. Keep raw child diagnostics private. A report records a rehearsal and grants no authority to promote.

The drills use private directories under /tmp and Unix sockets. Lab data, generated identities, logs, backup copies and control files are retained for investigation. Keep them access restricted. Use disposable storage with a retention policy. After an interrupted run, have the lab owner verify process identity and shutdown before retiring storage. Never restart an excluded writer.

## What gets measured

The local **recovery time objective** is 60 seconds per timed recovery. It applies to the measured intervals. The command has no single overall local timeout. Elapsed values are in nanoseconds. The local **recovery point objective** is zero missing acknowledged receipts through the controlled cutoff. Five receipts cover two restore cases, two failover cases and one isolated worker. A snapshot alone cannot establish coverage of later admissions. Production requires separately agreed time and data-loss targets.

| Stage | Clock or acceptance condition |
| --- | --- |
| restore | From verifying the offline backup through copying, checking the restored tree, startup, independent inventory and receipt checks, reinstall and successful dispatch of queued work. The completed result must survive. A deliberately changed copy and a missing receipt must be refused. |
| failover | From controller execution through writer exclusion, WAL replay, promotion, synchronous reseed, queued result and parity on both nodes. Stale and consumed authorizations must be rejected. |
| partition | From isolating the first worker's database socket through takeover, stale renewal and completion rejection, result, provider ledger and receipt verification. Two keyed deliveries must yield one provider update. |
| wire | The cut before commit must leave no run, task or event. After a lost commit reply the same key must recover the original receipt and produce one result. Changed payloads must be rejected. This unacknowledged case is accounted separately. |
| rolling | Seven end-to-end probes with a 15-second deadline each, including receipt replay and history checks. Require two periods of overlapping registration. The candidate uses a pooled session. |
| upgrade | In another private cluster, seed the earlier schema, install and exercise guarded work, complete pending work with the earlier client, and verify unchanged guarded history and refusal of retired work. |

```mermaid
sequenceDiagram
    participant A as Previous worker
    participant D as PostgreSQL authority
    participant B as Candidate worker
    A->>D: Register and serve initial probe
    B->>D: Register while previous worker remains live
    D->>D: Verify overlap and admit cutover probe
    A->>D: Drain and withdraw
    B->>D: Serve candidate-only probe
    A->>D: Register previous revision again
    D->>D: Verify overlap and admit rollback probe
    B->>D: Drain and withdraw
    A->>D: Serve rollback-only probe
    D->>D: Reconcile seven receipts and results
```

Rolling coverage concerns the sampled requests on one compatible authority. It cannot prove uninterrupted traffic between probes or online compatibility of every migration. The partition model interrupts the worker's local database path. It does not establish site-wide partition tolerance. The failover controller assumes one trusted OS owner with exclusive control over disposable processes.

## If a check fails

1. **Stop progression.** Keep admission, dispatch and external effects fenced on any affected recovery candidate. Preserve the last known good authority and independent records. Never retry promotion with a consumed authorization.
2. **Identify the gap.** Compare backup paths and bytes against the trusted source. Compare the manifest with its independent pin, then compare external receipt IDs, grants, revisions and provider effects. Treat changed content, missing evidence and unknown outcomes as blockers. See [restore evidence](restore-evidence.md) and [enterprise reconciliation](enterprise-reconciliation.md).
3. **Restore redundancy.** Confirm writer exclusion independently before any production promotion. Require timeline ancestry, a sufficient replay position, exact receipts and a healthy replacement. Consult [controlled promotion](automatic-failover.md). Quarantine the old timeline.
4. **Roll back workers carefully.** Stop new admissions if a prerequisite fails. Bring back a compatible known-good revision, verify registration and probe results, drain the failed revision, then reconcile again. Stay on the compatible schema. Never issue a blind downgrade or replay an uncertain external effect. Follow the [rollback rehearsal](rollback-rehearsal.md).
5. **Reopen under operator control.** Require independent approval and measured recovery against the site's own objectives. The [local report](qa/assurance.md) lists the remaining qualification work.

No application runtime default, customer database or schema is changed by installing this qualification tooling.
