# ADR 228 • One authoritative writer per tenant

Use a dedicated PostgreSQL database per tenant with a single authoritative
writer. Avoid cache propagation windows by pulling on each check. The cost
is additional round trips and loss of availability during a partition.
An atomic version comparison at central acknowledgement orders admission
against replacement. In-flight work may finish after revocation. Local evidence
and central acknowledgement are separate transactions. Reconcile decisions
separately from workflow effects. No new driver or changes to durable v1.

## CISO design sign-off
Runtime credentials may read policy and append decisions but must lack policy
write and schema privileges. Trust the operator, database administrator, host,
clock, pinned issuer configuration and reviewer service. Require transport
verification or a protected local socket. A compromised host could forge audit
counts. Reject unknown mappings and stale versions. No risk exceptions.

## Head of Data design sign-off
Security operations owns current grants and routes including principal IDs
for authorization only. Replace the entire active policy on change. Central
evidence contains version, node alias, decision and time. Use opaque node
aliases, restrict reports, configure retention and schedule cleanup even while
idle. Retain local journal controls under ADR 227. Operators own backup expiry,
mapping removal and policy recovery. Synthetic design review 2026-12-26.
