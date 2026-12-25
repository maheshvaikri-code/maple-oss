# Phase 7 · enterprise connector management

Class L. Enterprise and startup profiles. Operators need one place to control installed operations, understand failures and change access without restarting the agent. Keep existing connectors and unmanaged Gateway behavior compatible.

1. Centralize tenant-bound installation, disable/enable, access changes, search, removal and registry execution. Require explicit actor and resource grants, preserve per-call approvals and audit, and reject stale registry use after policy changes.
2. Provide a tenant-aware resolver with credential rotation, revocation, expiry, proactive single-flight OAuth renewal and safe refresh-token replacement through a trusted host callback. Never expose credentials in reports.
3. Enforce per-binding rate and concurrent call limits, open a circuit on repeated failures and allow one recovery probe. No automatic retries. Report passive health and rejections.
4. Integrate outcome and latency events with local MAPLE Observe, preserving audit priority and redaction. Allow host assessment of compatibility and qualification against a searchable built-in catalog. Report evidence separately from runtime status.
5. Exercise all layers together offline, including concurrent and failure cases, and provide operator docs and an isolated package. No real credentials, remote exchange, deployment, new dependencies, cross-process coordination or publication.
