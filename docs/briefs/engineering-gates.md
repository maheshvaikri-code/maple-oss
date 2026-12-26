# Phase 1 · Engineering standards and CI

Owners need evidence that sensitive workflows and shipped applications still work on each change. Scope is pull requests into main and pushes to main or development. No change to runtime contracts, credentials, dependencies, remote rules or deployment.

1. Require nonempty passing pytest evidence for named durable and application modules. Reject missing, malformed, empty, skipped, failed, errored or misleadingly named evidence. Retain every existing durable requirement. Cover adversarial fixtures and real pytest reports.
2. Run the existing upgrade and rollback drill from its fixed baseline in durable CI. Exercise HITL locally and in PostgreSQL.
3. Run locked Web build and tests, Web and Designer Chrome walks, canvas tests and an installed Bot CLI check outside the checkout. Expose stable check names and fail on errors.
4. Document control ownership, merge requirements, exception handling, evidence and remaining work. Add linked international quick starts and explicit HITL guidance. Verify targets and commands. No full product localization claim.
