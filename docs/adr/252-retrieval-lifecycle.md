# 252 · Scoped local retrieval

Chief Architect decision. Rebuilding a file retriever after every permission change risks stale cached hits. An external vector service adds a new trust boundary. Use a dedicated SQLite v1 file per tenant and workspace with no shared ranker. The trusted local owner controls the path, writes, authenticated actor identity, clock and independent recovery pin. No caller-selected paths, clock or identity in the operator trial.

Head of Data G1 sign-off. Store bounded text, opaque IDs, reader grants, revision and millisecond expiry. Owner is the embedding application. Sweep on successful operations and on explicit maintenance. Expiry and deletion retain only identity and revision tombstones, permanently reserving IDs. Backups are separate copies with independent retention. No regulated or personal data in this trial.

CISO G1 sign-off. Address cross-scope disclosure, stale grants, replay, clock rollback, incomplete writes, accidental damage and stale recovery. Use stable private POSIX storage, serialized transactions, full state integrity checks and an externally trusted digest for restore. Reject schema changes. Checksums do not protect against a hostile file owner. Host must retire old backups and drain in-flight requests before changes requiring immediate revocation. No exceptions.

Head of AI G1 sign-off. Feed only authorized, unexpired rows to the existing deterministic lexical retriever. Treat retrieved text as data. No model, vector provider or tool call. Local restart verification does not establish distributed durability.
