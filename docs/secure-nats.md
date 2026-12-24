# Directed messages over mutual TLS

Use this channel for live, direct Core `Message` notifications between
configured peers. Ordinary `Agent` NATS still refuses security controls.
Use the [secure routing preview](secure-routing.md) for directed Agent
messages with PostgreSQL registration. The standalone channel remains
independent of Agent routing, middleware and discovery.

## Provision a dedicated broker

The broker and certificate issuers are trusted. The broker sees plaintext
and authenticates the publisher by certificate. The receiver relies on
exclusive publish rights for each exact subject. A broker with wildcard
publishers, subject mappings, bridges or other access to those subjects can
forge provenance. Clients cannot inspect server ACLs. Deploy the generated
standalone configuration intact and control access to its files.

Use a dedicated private CA for clients. Issue one unique, CN-only leaf per
agent, with no SAN or other subject attributes. Do not issue alternative
certificates that map to the same identity. Use a separate server certificate
with the endpoint DNS name or IP in its SAN. Clients trust the server CA.
Protect private keys with owner-only file permissions. Keep the CA signing
keys offline. Use absolute paths in trusted configuration.

Install MAPLE with the existing `nats` extra. Tested locally with nats-py
2.17.0 and nats-server 2.10.29. Both sides require TLS handshake first.
Generate the server file on the broker host with the following script.

```python
from pathlib import Path
from maple.broker.secure_nats import Link, broker_config

links = (Link("alpha", "beta", "work"), Link("beta", "alpha", "reply"))
base = Path("/etc/maple")
config = broker_config(
    links, host="127.0.0.1", port=4222,
    ca_file=base / "client-ca.pem",
    cert_file=base / "server.pem", key_file=base / "server.key",
)
print(config)
```

Redirect stdout to a new private file. Check it with
`nats-server -t -c server.conf` and start with `nats-server -c server.conf`.
The example binds loopback. For a private network, configure the selected
interface, certificate SAN, client URL and firewall together.

## Exchange a message

Use matching links on each endpoint. Agent and link names accept 1–64 ASCII
letters, digits, underscores or hyphens. A link grants one direction on
`maple.secure.v1.<sender>.<receiver>.<link_id>`. The link ID is public.
Each side independently applies its configured separation policy.
Keep policies immutable during use.

```python
import asyncio
from pathlib import Path
from maple.broker.secure_nats import Link, SecureNats
from maple.core.message import Message
from maple.security.separation import SeparationOfDutiesPolicy

work = Link("alpha", "beta", "work")
reply = Link("beta", "alpha", "reply")
policy = SeparationOfDutiesPolicy().allow("alpha", "beta").allow("beta", "alpha")

def peer(name):
    base = Path("/etc/maple")
    return SecureNats(
        name, (work, reply), policy, url="tls://127.0.0.1:4222",
        ca_file=base / "server-ca.pem",
        cert_file=base / f"{name}.pem", key_file=base / f"{name}.key",
    )

async def run(name):
    async with peer(name) as channel:
        if name == "alpha":
            await channel.send(Message("PING", sender=name, receiver="beta")
                               .with_link(work.link_id))
            return await channel.receive(reply, timeout=10)
        request = await channel.receive(work, timeout=30)
        await channel.send(Message("PONG", sender=name, receiver=request.sender)
                           .with_link(reply.link_id))

# Run asyncio.run(run("beta")) first, then asyncio.run(run("alpha"))
# in the sender process. Each process needs only its own key.
```

## Failure and trust boundaries

- Use one event loop per session and one reader per incoming link. Subscribe
  before sending. Core NATS offers at-most-once delivery. A flush confirms a
  broker round trip. There is no application acknowledgement, replay defense,
  durable queue or automatic reconnection. Verify durable ownership separately.
- Envelopes use the exact Core `to_dict()` shape, UTF-8 JSON, unique keys,
  finite numbers, at most 256 KiB and nesting depth 64. Both endpoints
  reject unpaired Unicode surrogates in decoded keys and values, including
  JSON escapes. Valid supplementary characters round-trip unchanged. Each incoming link
  buffers at most 128 messages or 1 MiB. Invalid frames are consumed and
  raise `SecurityError`. Handle that exception before calling application code.
- Metadata, including [trace context](distributed-monitoring.md), survives
  transport. Treat it as untrusted. Separation policy guards payloads for its
  configured message types. Applications must validate expected types, payload
  schemas and metadata before use. Keep prose and secrets out of metadata.
- Bad configuration raises `ValueError`. File, TLS and driver errors propagate.
  The client checks its leaf identity and rejects missing handshake support.
  Session errors, including ACL denials, invalidate the channel. Reopen a new
  session after fixing configuration. Connection, publish and flush have
  five-second deadlines. A receive timeout raises the driver's timeout error.
- To revoke a link or replace credentials, stop affected sessions, regenerate
  ACLs, update trust material and restart the dedicated broker. Reconnect with
  the same revised topology. Removing a link on the sender alone is insufficient.
  The [rotation exercise](qa/enterprise-rotation.md) observed delivery to
  an established session after a live CA change.

For a disposable loopback check, place `nats-server` on PATH and run
`python -m pytest -o addopts= tests/broker/test_secure_nats.py -q`.
The tests issue temporary certificates. Verify there are no skips.
