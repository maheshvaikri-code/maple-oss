# Mailbox development · G2

Scope and acceptance are in the [brief](../briefs/mailbox.md) and
[decision](../adr/174-mailbox-profile.md). Address, context and JSON
primitives feed profile validation and the legacy adapter. Then integrate
stateless federation and delivery decisions, package schemas and fixtures,
and test the installed artifacts. Existing Core and AgentInbox remain
compatibility baselines. Use graph fallback through direct source inspection
because graphify and its graph are absent. Roll back by removing the
optional namespace and its packaging entries. No migration or deployment.
