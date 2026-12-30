# ADR 262 · Enterprise Workspace lab

Use a separate opt-in mode over the team gateway, isolated database name maple_workspace_enterprise and additive enterprise tables. Extending every team launch would mix access policies and allow old gateways to bypass controls. A second independent application would duplicate revision and review semantics. Reuse TeamStore and the Studio verifier. Graphify was unavailable. The Python AST import graph shows tools.workspace delegates to _workspace_team, _workspace_pg and _workspace_state. No Core change.

## Governance decisions

Head of AI · Synthetic local specialists only. Use grounded extractive answers and explicit evaluation for the new path. Retain Qwen 1.7B and 8B in Phase 48. Reject unbounded inference and arbitrary tool execution. Count deterministic agent input units and estimate synthetic costs separately from provider billing.

Head of Data · The lab operator owns the private PostgreSQL database for the duration of this experiment. Conversations and selected excerpts persist there until lab disposal. Avoid a second raw document store. Archive reversibly. Keep immutable metadata and private conversation state separate. No customer data.

CISO · Reuse Studio's authorization code verifier and fixed server assignments instead of browser claims. Limit endpoints to loopback. Isolate Studio authority. Treat documents and tool responses as data. Escape text, deny unexpected fields, cap resources, reject stale approvals and fail closed on identity, database or policy failure. Stop local listeners to roll back. No exception or production authority.

## Approval boundary

A separate tenant budget key may change the synthetic per-agent token ceiling and aggregate estimated cost ceiling using an expected policy revision. Existing reader keys cannot change policy. Only authors can archive or restore completed conversations. The same-origin browser SDK is approved as a versioned contract without package publication.
