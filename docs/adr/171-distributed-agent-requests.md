# ADR-171 · Distributed Agent requests

Accepted for local implementation. Chief Architect and CISO design review.

Use the existing MAPLE reply envelope over the agent's subscribed subject.
The normal handler already copies correlationId and reverses the route.
Native NATS inbox RPC would require a second wire convention and changes
to responding handlers. A second subscriber would duplicate delivery and
make cleanup harder. Keep existing temporary subscriptions where supported.

On brokers without temporary subscriptions, a started agent owns one
in-process waiter per active correlation ID. Track the intended peer and
match the recipient too. Register before sending. Bound presence discovery
and reply waiting by one monotonic deadline. Never retry an admitted request.
A stop cancels waiters. A transport error prevents startup. Capacity and
latency beyond the tested examples are unknown.

## Threat model and limits

A peer with permission to publish can forge messages and presence. Correlation
is routing only. Use a private, authenticated broker with subject permissions,
transport protection and mutually trusted participants. No new listener,
security exception or change to ADR-157. Core NATS offers no replay guarantee.
On loss of the broker, check connectivity and ACLs before restarting agents.
Revisit for durable delivery, untrusted tenants or replicated identities.
