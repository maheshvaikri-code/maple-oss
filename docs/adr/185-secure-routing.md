# ADR 185 · Bind an Agent route to a live identity
Opt-in internal preview. One dedicated NATS trust domain per workspace and
capability, matching immutable link lists and separation policy, single-use
broker per Agent. Require lowercase login = agent ID = certificate CN.
Only the dedicated PostgreSQL authority decides liveness. Avoid cached
positive grants and exposing incarnation tokens, including to peers.
Agent configuration with conflicting controls must fail. Admit messages
once at each boundary. Already accepted work needs separate reconciliation.
CISO design disposition at G1 limits use to a trusted isolated broker
with exact publish ACLs and private TLS. Stop the broker to evict retired
sessions during trust rotation. No changes to ordinary broker factories.
