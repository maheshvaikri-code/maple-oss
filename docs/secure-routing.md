# Directed Agent routing · internal preview

This adapter connects a regular Agent to a [secure NATS channel](secure-nats.md)
and a PostgreSQL Registry. Choose it for live, directed notices whose loss
the application can recover from its durable state. No queue replay,
broadcast, delivery acknowledgement or automatic reconnect. The ordinary
NATS factory retains its existing security refusals. This preview requires
Python 3.11+ and both the durable and nats extras.

## Provision the trust domain

Dedicate an isolated broker, exact subjects, unique client credentials and
a private database workspace to one capability. The NATS subject does not
carry a workspace or capability. Never share it across trust domains.
Use a lowercase ID suitable for all three systems, for example alpha.
The CN, Agent ID, PostgreSQL login and registry ID must be identical.
Keep client keys and passwords private to their process. Use the
[certificate and ACL instructions](secure-nats.md). Strict clients need
a CA key usage and subject key identifier, plus an authority key
identifier on the leaves. Keep verification enabled.

As the owner of a dedicated database, install the updated schema, then
grant each existing login its capability. Repeat the grant step after an
upgrade so existing users can execute the new route check.

```python
owner.install()
for name in ("alpha", "beta"):
    owner.grant(name, "lab", "worker", "notice@1")
```

## Start one Agent per process

Supply name from trusted configuration. Database.from_env() must use that
login and a private Unix socket or verified PostgreSQL TLS. Configure
the broker with the same two Link records. The Agent URL identifies
the configured endpoint. SecureNats makes the actual TLS connection.
The injected adapter checks the URL and refuses separate SecurityConfig
or PerformanceConfig settings it cannot enforce.

```python
from pathlib import Path
from typing import Any, cast
from maple.agent.agent import Agent
from maple.agent.config import Config
from maple.broker._secure_agent import SecureAgentBroker
from maple.broker.secure_nats import Link, SecureNats
from maple.core.message import Message
from maple.durable import Database, Registry
from maple.security.separation import SeparationOfDutiesPolicy

def endpoint(name: str, certs: Path):
    links = [Link("alpha", "beta", "work"), Link("beta", "alpha", "reply")]
    policy = SeparationOfDutiesPolicy().allow("alpha", "beta").allow("beta", "alpha")
    channel = SecureNats(
        name, links, policy, url="tls://127.0.0.1:4222",
        ca_file=certs / "server-ca.pem",
        cert_file=certs / f"{name}.pem", key_file=certs / f"{name}.key",
    )
    routes = SecureAgentBroker(channel, Registry(Database.from_env(), "lab"), "notice@1")
    config = Config(name, "nats://127.0.0.1:4222", capabilities=["notice@1"])
    return Agent(config, broker=cast(Any, routes)), routes
```

Register a handler before starting each endpoint. Start beta first and
keep it running. On alpha, use the returned agent and routes as follows.

```python
agent.start()
try:
    if "beta" in routes.discover():
        result = agent.send(Message("PING", receiver="beta").with_link("work"))
        if result.is_err():
            raise RuntimeError("Notice was not confirmed")
finally:
    agent.stop()
```

## Operational limits

- Discovery filters the configured outbound links using the separation
  policy and current registrations. It performs a live authority lookup
  per peer, so keep the peer list small. Agent.registry remains local.
  A positive result is a point-in-time observation. No result can also
  mean the authority is unavailable.
- The broker subscribes before registering. Registration has a 30-second
  TTL and renewal is attempted every 10 seconds. Send and inbound
  admission each verify current login bindings, grants, expiry and the
  local incarnation. A failed check denies traffic. The authority
  identifies a peer principal, not a unique publishing socket. Anyone
  sharing that certificate may act as the principal while registered.
- Keep the policy immutable. Start and stop from one controlling thread.
  A successful send confirms a flush. Core delivery can still fail.
  Nonprintable message types and excess arrivals at 128 queued messages
  are refused. Filtered readers may return already accepted items.
  Inspect routes.get_statistics() for delivered and refused counts.
  Agent.running alone does not establish broker health. On session
  failure stop and replace the entire endpoint.
- Before rotating identities, freeze work, drain the retiring login's
  sessions and stop every affected broker to evict existing clients.
  As owner, call the internal helper
  `maple.durable.registry._retire_route(owner, "lab", "beta", "notice@1")`
  to remove the grant and expire the matching registration in one
  transaction. A mismatched or absent record raises STALE_AGENT and
  rolls back. Reconcile in-flight work separately. Do not reuse a
  login for a different person or service. Verify retired credentials
  fail against the current server before resuming. A CA reload alone
  [left a connection active](qa/enterprise-rotation.md).
