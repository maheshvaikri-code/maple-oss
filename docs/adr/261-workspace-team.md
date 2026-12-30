# 261 · Private team Workspace

Accepted for synthetic trials. Use the existing Durable PostgreSQL driver over a private Unix socket. A tenant row serializes short updates. Reuse the current state machine in the transaction and commit each change together with its audit row. Run model inference outside locks and recheck the parent at commit. Races can repeat pure computation, never a review effect.

CISO co-sign — trust the lab operator and database owner. Generate per-launch bearer keys, scope each to one synthetic subject and role, isolate the read-only Studio listener and deny unrecognized actions. No claims of enterprise SSO, database-owner-proof immutability or production write authority.

Data governance co-sign — one shared author queue per tenant. Restrict historical drafts to authors, latest submitted text to reviewers, metadata to Studio. Store only synthetic data in the explicitly selected lab. Keep raw content, keys and client IDs out of telemetry. Retention belongs to the lab owner.

AI governance co-sign — only explicitly enabled loopback Qwen may receive bounded synthetic history. Treat outputs as proposed text, never executable actions. Show provenance. Use reported usage only and label configured estimates. No outbound model calls.
