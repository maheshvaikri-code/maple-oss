# ADR 227 • Managed admission and evidence

Accepted for local implementation. One policy per tenant and listener, with
immutable operator-supplied grants and route labels. Use the existing AccessPolicy
review semantics. A centrally provisioned snapshot avoids remote lookups in
dispatch. The host must synchronize versions across processes and after restart.
Admission evidence describes the policy decision only. Workflow effects have
separate receipts. A token can expire even after the decision.

## CISO design review
Approved with exact matching, no wildcard or privilege fallback, fail closed on
unavailable evidence, and independent assignment checks on each decision.
Threats include stale grants, confused tenant routing, self-review, journal
exhaustion and accidental disclosure. Trust the host, clock, assignment provider,
private filesystem and secret custody. Local operators can replace or roll back
the store. No claim of tamper-proof storage. No exceptions accepted.

## Head of Data design review
Security operations owns decision time, policy version, classification, review
indicator, outcome and keyed pseudonyms for access investigations. These are
linkable personal data. Restrict access, use a separate secret per tenant, and
configure retention in seconds before use. Schedule maintenance even when idle.
Privacy owner reviews retention and backup expiry before deployment and at each
policy change. Design reviewed 2026-12-26 using synthetic data only. Report
only aggregates. Route labels depend on trusted host classification and cannot
detect sensitive data inside payloads.
