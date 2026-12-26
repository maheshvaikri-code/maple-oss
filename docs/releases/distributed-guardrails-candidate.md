# Phase 5 · Private development candidate

The [brief](../briefs/distributed-guardrails.md) is met for the private PostgreSQL backend at 131c9fe. Independent code, security and QA reviews passed. See [verification and remaining limits](../qa/distributed-guardrails.md), [operator guide](../distributed-guardrails.md) and [retrospective](../retro/2026-12-25-distributed-guardrails.md).

The test build retains the checkout's version metadata. No tag, push, publication, upgrade of an existing deployment or live provider action was performed. The local trial exercised multiple processes on one host. The full-rate soak and cross-host qualification remain separate.

For rollback, stop new guarded submissions and scheduling. Let valid steps finish or retire their plan if immediate containment is needed. Examine outstanding intents and independently fence any worker with an ambiguous external operation. Keep the guarded authority and corresponding code available for review and reconciliation. Preserve the additive tables and events. Legacy workers must not resume guarded runs. Reinstall the prior runtime only for its own local or static workflows.
