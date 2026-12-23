# Distributed agents · Class L

The user requested distributed MAPLE and confirmed ADR-170. Support a worker
and a caller in separate Python processes using the same reachable NATS
service. Keep the Agent interface and Message JSON. Use trusted peers on a
protected network. Assume unique agent IDs and one active instance per ID.

1. A bounded queue rejects excess sends and drains accepted messages in order.
2. Failed connection or subscription leaves no running agent or NATS loop.
3. A started caller receives the matching worker reply across processes,
   including immediate calls during presence discovery. Concurrent requests
   cannot consume each other's replies.
4. Wrong peers cannot satisfy a waiter. Timeout, rejection and shutdown
   release pending calls. Unrelated messages reach normal handlers.
5. Ship a two-terminal example and document trust and delivery limits.

No external deployment, hosted registry, distributed persistence, new
dependencies, or security-policy downgrade. Physical host testing is outside
the available local environment.
