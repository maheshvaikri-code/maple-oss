# Phase 40 · Persistent retrieval lifecycle

Run the following command from a trusted MAPLE checkout with Python 3.10 or later, runtime dependencies and local POSIX storage. It accepts no arguments. It uses temporary synthetic documents and a local lexical ranker. It needs no provider, keys or existing corpus.

~~~sh
python -m tools.retrieval_lifecycle
~~~

A zero exit means the synthetic lifecycle checks succeeded. Any other exit blocks qualification. Check private temporary storage, installed dependencies and the focused tests in the [verification record](qa/retrieval-lifecycle.md). The trial does not open an operator database. The helpers are private and do not change the behavior of existing in-memory, file or vector retrievers.

## What a read means

The trusted application authenticates the caller and selects a dedicated file for the tenant and workspace. It supplies a reader ID and a trusted clock. A caller with direct access to the file can bypass the application, so keep the database and its directory private. The reader grants govern retrieval only. The application retains all write and maintenance authority.

~~~mermaid
sequenceDiagram
    participant H as Trusted host
    participant C as Scoped SQLite corpus
    participant R as Fresh lexical ranker
    H->>C: Bind tenant and workspace
    H->>C: Request visible rows for actor and time
    C->>C: Validate state and reject clock regression
    C->>C: Expire due rows and check grants
    C-->>H: Authorized text only
    H->>R: Index this snapshot and rank query
    R-->>H: Bounded hits with source keys
~~~

Ranking uses a fresh snapshot each time. A higher revision replaces the full grant list along with the text. A revoked reader cannot use a new search to read the prior version. A read already in flight may finish against its earlier snapshot. Drain readers before a change requiring an immediate cutoff. The host must separately retire any copies it returned, cached or logged.

## Retention and limits

| Control | Behavior |
| --- | --- |
| Scope | One tenant and workspace per private local file. Use a stable owner-only directory and a regular single-link file with mode 0600. |
| Capacity | At most 256 document IDs per file, including tombstones. Each live document has up to 8,192 UTF-8 bytes and 32 distinct readers. |
| Identity | Tenant, workspace, document and reader IDs use 1–64 ASCII letters, digits, hyphens or underscores. Never reuse retired IDs. |
| Query | Up to 1,024 UTF-8 bytes. Return 1–20 requested chunks, default 5, or fewer if the query has fewer matches. |
| Time | Milliseconds from a trusted clock. The stored time cannot decrease. At the exact deadline a document is already expired. |
| Retirement | A successful timed operation sweeps due records. Schedule explicit sweeps during idle periods. Failed transactions roll back. Expiry and deletion clear live text and reader grants, retaining identity and revision. |

The bounded design checks the complete corpus and rebuilds the authorized index. Plan capacity before ingest. When the file fills, stop writes and review retention and migration needs. Do not remove tombstones to make room.

## Recovery and withdrawal

1. Stop all users of the file. Capture its validated state digest after the last committed operation. Keep the current pin independently in trusted storage. Even a read can advance time and change the digest.
2. Copy only a clean, closed database without pending journals. Keep it private. Do not overwrite a live file or reuse its path while handles exist.
3. Open the candidate copy at a fresh path with the expected scope and current pin. Reject any mismatch. Never derive the expected pin from the copy under test.
4. Recheck current time, grants, a surviving document and retired IDs before switching readers. If a pin is missing or stale, stop and reconcile with the authoritative source. Do not accept an older backup just because it opens.

The digest detects accidental changes and distinguishes snapshots when the caller holds the latest trusted pin. Ordinary reopen without a pin cannot detect rollback to an internally consistent older file. This trial does not provide an external checkpoint service, cross-host coordination or secure physical erasure. Backups and filesystem snapshots can still contain earlier content. Apply separate access and retention policies to them.

To withdraw the feature, stop the trial and any private integration, preserve files according to retention requirements and revert the source change through review. Existing retrievers need no migration.
