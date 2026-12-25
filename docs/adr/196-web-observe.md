# 196 · Page-local observation
Use a private bounded in-memory window per document. No global instrumentation, event listeners for user payloads, persistent history, backend or extension change. Treat the bundled page as trusted. Allowlist values on construction and copy scalars only, random UUIDv4 trace IDs, fixed categories, millisecond timing. Never log raw errors or user values. Clear drops earlier attempts including pending ones. Operator-initiated unsigned JSON snapshot only. Existing Core Observe v1 export remains separate. Dashboard problems must not change workflow outcomes.

G1 governance decisions within existing policies

- Head of Data co-sign. Keep 50 terminal traces in completion order for this page lifetime, explicit clear and pagehide reset. Operator owns any downloaded file.
- Head of AI co-sign. Evaluate deterministic rules against inputs independently. No classifier ground truth, accuracy or token claims. No model changes.
- CISO co-sign. No new capabilities or external sink. Download contains operational metadata and can correlate to a comparison by ID. No trust or authenticity claim.
