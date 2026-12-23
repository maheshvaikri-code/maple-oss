# ADR-172 · One authority for durable work

**Proposed for review · 2026-12-22 · no runtime change**

[Product brief](../briefs/durable-runtime.md) · [Plan and gates](../plans/durable-runtime.md)

## Decision proposed

Add an opt-in durable worker runtime. One PostgreSQL database owns accepted runs, ready work, timers, lease generations, checkpoints, effects, approvals and ordered run history. Workers can claim work directly from the database. Core NATS continues carrying transient traffic. Introduce optional wakeups only if measurement shows that polling misses the latency budget. Wakeups carry opaque references and confer no authority.

Existing [agent messaging](171-distributed-agent-requests.md) remains useful for live requests. A successful send is never upgraded to a durable receipt. The durable API requires explicit submission and lookup. No automatic fallback when the database is unavailable.

## Build, integrate or defer

| Option | Advantage | Decision criterion |
| --- | --- | --- |
| PostgreSQL with MAPLE step execution | A single transaction can bind progress, ownership, scheduled work and the audit event. | Recommended if the pilot survives stale writers and crash recovery using a small, explicit state machine. |
| [Temporal](https://docs.temporal.io/workflow-execution) adapter | Existing engine for durable workflow histories, replay and long-running orchestration. | Prefer when customers already operate Temporal or need arbitrary orchestration, versioning and timers beyond the bounded pilot. Temporal would own scheduling and retry, MAPLE would supply activities. |
| [JetStream](https://docs.nats.io/concepts/jetstream) as primary queue | Persistence and acknowledged redelivery for message streams. | Reconsider for durable messaging demand. Acknowledging a stream position alone cannot commit MAPLE state, an approval and a successor together. |
| [SQLite](https://www.sqlite.org/wal.html) as a second authority implementation | Low setup cost for transactional single-host jobs. | Defer a second dialect and migration suite. WAL requires a shared host. Preserve existing local stores and revisit after measuring demand, consistent with ADRs 123 and 130. |

[PostgreSQL row locking](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE) provides a candidate queue claim mechanism. Limit skipping locked rows to picking eligible work. Recheck versions and ownership on every mutation. Test starvation and fairness. Never infer aggregate correctness from a skipped row.

## Boundaries and invariants

1. **Admission.** Authenticate the principal, authorize the operation and validate the bounded, versioned input. A unique key covers workspace, caller and submission key. Bind it to a canonical digest of input, workflow version and policy. Commit the receipt, run, first work item and event together. Return success after commit. A lost commit response means unknown outcome. Look up or resubmit the same key. Use a new key for intentional repeats.
2. **Ownership.** A short transaction chooses due work, increments an ownership generation and assigns a lease using database time. Each renewal, completion, cancellation and takeover checks the expected version and current generation. Completion also checks lease validity at the guarded transition. Reject stale writers even if a worker name is reused. No network calls or user code inside the transaction. Stop new claims and dispatch on loss of authority.
3. **Progress.** Pin workflow, handler, model configuration and serialization versions. In one guarded transaction write the result, new checkpoint, ordered event, next eligible work or timer, and any notification intent. Uniqueness constraints protect each logical step instance and join. Deliver notifications separately with stable IDs. A repeated notification or missing wakeup must not change the outcome.
4. **External effects.** Write an intent before dispatch. Derive a stable action key from workspace, run, logical step, branch or repetition and action ordinal. Bind it to an input digest. Never include the retry number. Retry pure work within a budget. For idempotent providers use the same key within the provider's deduplication window. For uncertain effects without that protection, record a reconciliation requirement and halt dependent work. Absence of a result is not proof of failure. Stale workers may still have reached a provider. Database fencing only protects database writes.
5. **Human decisions.** Bind approval to the action digest, identity, policy version and expiry. Atomically consume a valid decision once. Check revocation before dispatch. Cancellation blocks new work and records in-flight uncertainty. It cannot undo a sent request. Resolution requires an authorized principal, evidence, a reason and a version check. Record any compensation as a new action.
6. **Recovery.** Resume from committed step boundaries. Restore recorded model or tool results where policy permits. Never regenerate a committed choice during inspection. If an output is missing, use the effect policy, including model spend limits. Quarantine incompatible versions until a compatible worker or explicit migration is available. Bound fan-out, data size, retry attempts, elapsed time, connections and retained history.
7. **Availability.** Database durability and replication settings define the loss boundary. Prove worker-loss recovery with the database intact. Separately measure backup restore point and recovery time against a known receipt set. After restore, freeze dispatch until the external action ledger has been reconciled. No claim of zero data loss after destruction of the authoritative store.

## Governance conditions for implementation

**Head of Data review** — Version every record. Runtime engineering owns the run and event schema. The deployment operator owns storage, backup, retention and deletion. Capture a payload reference or a minimum necessary result, separate from operational metadata. Set explicit retention horizons for runs, approvals, action keys, backups and deletion markers before accepting real data. Never expire deduplication evidence while a retry is permitted. Require a deletion and restore test with synthetic records.

**CISO review** — Trust only authenticated identities and authorized database operations. Use separate migrator, submitter, worker and operator privileges. Bind claims to permitted queues and workflow versions. Reject forged notifications, unauthorized reads and cross-workspace mutations. Redact logs and exports. No raw credentials, prompts or tool arguments in telemetry. Keep unsupported transport policies fail-closed. Require independent G5 verification. No exception granted.

**Decision status** — Design conditions are proposals. Record final governance co-signatures against the schema, permissions and retention contract before implementing storage. No change to vendor or model policy. Reopen this decision if the pilot requires a second source of truth, cannot meet recovery bounds or needs general-purpose replay.
