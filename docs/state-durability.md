# What MAPLE remembers

**A durable workflow can outlive its worker.** MAPLE saves explicit records
at defined boundaries. A replacement worker needs a compatible handler,
database access and the right grants. It cannot restore the process stack,
a running model stream or unsaved application variables.

| State | Where it lives | What survives process loss |
| --- | --- | --- |
| Default agent, pending requests and queue | Process memory | No automatic restoration of an active call or unsent queue |
| Conversations, agent runs, approvals and graph checkpoints | In-memory or explicit file stores | Saved records when the replacement can access the same persistent files |
| Agent memory | Working memory is local. Episodic and semantic memory use the selected StateStore | The default is memory. Persistent backends can retain saved entries. This does not share all conversation context automatically. |
| [Durable workflow](durable-runtime.md) | Optional PostgreSQL authority | Receipts, task progress, attempts, approvals, recorded results and history. A compatible worker can take over eligible tasks after lease expiry. |
| [Coordination](coordination.md) | Explicit PostgreSQL workspace | Versioned memory and owned checkpoints. Manual handoff or configured succession fences the former owner's checkpoint writes. |
| [Shared context](shared-context.md) | Opt-in PostgreSQL coordination workspace | A bounded transcript and versioned facts, shared with all authorized workspace participants |
| [Durable exchange](durable-exchange.md) | PostgreSQL request and reply records | Pending requests and committed results, retrievable across client restarts |
| [Succession](succession.md) | Operator-configured PostgreSQL rules | A designated worker can scan for checkpoints after the previous owner's coordination grant is removed |
| [Secure NATS](secure-nats.md) | Live broker and in-process buffers | No durable delivery receipt or replay. Recheck the database if a notification is lost. |
| [Mailbox](mailbox.md) | Host transactions | Host must persist the inbox, retry data, duplicate evidence, receipts and legacy mappings. |
| [Evaluation ledger](distributed-monitoring.md) | Local SQLite campaign file | Committed counters and cursors, plus a bounded replay window. No full outputs or prompts are stored in this ledger. |

## One failure, three outcomes

A worker submits an invoice to an external service and crashes before recording
the response. The durable run still exists. What happens next depends on
the step policy.

- A pure calculation can be repeated. Never label a payment as pure.
- A keyed operation can be retried with the same stable key if the provider
  enforces deduplication throughout the retry window.
- An opaque operation with an uncertain outcome requires reconciliation
  before proceeding. Inspect the provider's evidence before retrying.

A saved approval, a delivered notification and a confirmed external effect
are separate facts. For an enterprise deployment, store critical facts
before acknowledging them. Keep durable storage and backups outside the
worker's failure domain. The [local recovery drills](qa/durable-runtime.md)
verify process recovery on one machine. Independent host loss remains open.
