# ADR 264 · Extend the isolated Workspace lab

The durable engine already owns leases, stage history and uncertain outcomes. Workspace owns admission, conversational state and review. Keep those responsibilities separate. An incident can be closed locally only with explicit authority and immutable evidence. Never invent a successful evaluator output. Reuse fixed handbook operations, bounded history, the two gateway profiles and Studio metrics. The local scale trial creates separate processes over one private PostgreSQL socket. That topology cannot establish multi-host availability.

AI policy · Deterministic routing and offline quality fixtures. Preserve the unverified model label, model pin and human decision. No automated retries of an opaque call.

Data policy · Synthetic private storage. Reports contain counts and bounded classifications. Avoid copying conversations or credentials into operational reports.

Security policy · Keep operator authority distinct from author, reviewer and budget permissions. Reject mismatched identity, stale state and live work. Add no production controls. Roll back by stopping the isolated lab and starting a new database with the previous launcher. Keep evidence private.

## Audited closure and inspection

The operator session exists only in a newly initialized, private Unix-socket lab. The launcher issues high-entropy per-tenant operator keys independent from gateway sessions. Keep only their digests in PostgreSQL. The local owner is trusted and can see every generated key. This is role separation within a disposable exercise, not isolation against the machine owner. Do not enable it in the OIDC profile. No HTTP handler receives this authority.

Inspect by durable UUID, never by an arbitrary question or author name. Reveal only fixed workflow metadata, task state, generations, revision and ordered progress. Use the installed versioned definition for planned stages even before their tasks exist. Exclude payload, caller-selected submission key, agent identifier, free-form reasons and output. Redact CLI errors and avoid secrets in process arguments.

Serialize closure with the tenant lock used for admission, then lock the durable run. Require the same principal, handbook version, tenant, submission, actor, thread, parent, question, expected revision, terminal state and no live gateway lease. Commit a permanent admission refusal and remove only the matching reservation in the same transaction. Preserve durable history, pending evidence in the original task payload and the immutable operator receipt. A later attempt with the same submission ID conflicts even if the caller or body changes. An uncertain run still counts against Core capacity. A new ID is a new request and must never be generated automatically as a recovery action.

Negative cases include a wrong operator key or tenant, stale revision, ordinary approval credential, in-flight work, duplicate closure and repeated submission. Compare the untouched blue tenant and the next independent red request. A missing or malformed incident must not release anything.
