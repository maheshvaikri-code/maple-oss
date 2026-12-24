# Rotate two private NATS brokers locally

Run the drill from a source checkout with the development and NATS extras
installed and `nats-server` on PATH. Leave `SSLKEYLOGFILE` unset. The drill
uses the [secure NATS](secure-nats.md) test certificate helper and creates
two independent listeners on IPv4 loopback. It accepts no remote addresses.
Use an isolated host where no other process will connect to the test ports.

```sh
python -m tools.fleet_rotation_drill
python -m pytest -o addopts= -q tests/broker/test_fleet_rotation.py
```

Check for zero skips. Local output with nats-server 2.10.29 and nats-py
2.17.0 included the following lines. Asyncio also logged SSL
`eof_received` warnings during disconnect.

```text
2 brokers rotated, 4 sessions evicted, 4 retired logins rejected, 2 fresh deliveries
stale trust on broker 2 detected, both brokers stopped
```

## What the checks establish

1. Alpha sends a unique PING to beta on each broker. The drill keeps all
   four sessions open with reconnection disabled.
2. The private coordinator stops every broker and confirms process exit and
   client closure before starting any replacement on the same addresses.
   A [live CA reload](qa/enterprise-rotation.md) can leave old sessions active.
3. On each replacement, both retired clients attempt to reconnect while
   trusting the new server issuer. Each failed handshake must produce a new
   unknown-authority entry in that broker's log. An outage alone fails the
   drill. Only after every rejection does the coordinator check exact PING
   delivery with fresh identities on each broker.
4. The second trial adds the old issuer to the second broker's new trust
   bundle. The coordinator must detect a successful retired login there
   and stop both replacements. The drill checks both exit statuses before
   routine cleanup. Other failures propagate.

## Limits and recovery

The operator owns the complete, distinct endpoint inventory and exclusive
control of admission. The lab owns all child processes and sends synthetic
traffic only. This exercise covers standalone brokers on one host. It
cannot establish revocation across a site's cluster, proxies or client pools.

Keep admission closed throughout. Any failed phase, timeout or cancellation
triggers bounded shutdown attempts at every controlled endpoint. If shutdown
cannot be confirmed, retain independent isolation and escalate. Do not
automatically restore old trust or retry a partial cutover. Reconcile
in-flight messages against external receipts, account for all sessions
and review broker configuration and rejection logs before an operator
authorizes traffic. Core NATS provides no replay for interrupted deliveries.
