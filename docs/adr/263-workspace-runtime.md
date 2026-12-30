# ADR 263 · Durable specialist handoff

A dedicated opt-in local profile uses MAPLE DurableClient and DurableWorker over a private socket in maple_workspace_runtime. A fixed three-stage linear graph limits authority. In-gateway execution would not survive process loss. Broker fan-out alone would add another service without the existing transactional checkpoints. Use the native durable task definition, since the pure graph compiler cannot represent an opaque model step.

Head of AI · Explicit operator choice of offline, qwen3-1.7b or qwen3-8b. No automatic fallback. Inference is opaque, bounded by the existing request timeout and 512 completion limit. Use synthetic local responses only in verification. Mark generated responses and require a human decision before any receipt. No payments or external writes.

Head of Data · The lab owner controls the temporary database containing questions, limited history, durable task inputs and outputs, usage and review evidence. Use the fixed handbook only. Leave document and inventory processing to Phase 49. Keep the database across gateway restarts only for synthetic recovery tests. Dispose with the lab. Browser progress projects only allowlisted metadata from ordered task history.

CISO · Bind account, tenant, parent and payload to a durable submission. Pin runtime configuration in the database. Only authenticated authors may dispatch. Keep worker selection server-side, isolate red and blue, and enforce the Phase 49 budget reservation and lease before committing. A model step with unknown effects must stop for reconciliation. No automatic takeover of unknown model effects, production authority or credential changes. The local database owner and launcher are trusted. Stop the disposable processes to roll back.
