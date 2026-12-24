# Broker credential rotation · local observation

**Freeze traffic and disconnect affected sessions before replacing trust.**
A peer authenticated under the old issuer still received a message from a
newly authenticated sender after the live CA reload in this experiment.
Rejecting a new connection proves nothing about established sessions.

## Operator procedure

1. Stop affected publishers, consumers and reconnect loops. Account for
   in-flight work using independently recorded receipts. Core NATS does
   not replay messages lost during the stop.
2. Remove retired principals and routes in broker authorization. Invalidate
   sessions at every broker, gateway and pool. Record connection inventories
   before and after. If any session cannot be accounted for, keep admission
   blocked and escalate to the infrastructure owner.
3. Install the reviewed routes, replacement identities and CA material.
   Restart the dedicated brokers under the site's maintenance plan. Keep
   old credentials disabled. Verify the deployed trust configuration and
   that retired connections and queued client work cannot reappear.
4. Use a test principal to check permitted delivery, denied routes, and
   rejection of an old client certificate while still trusting the current
   server. Record the server-side reason. An unreachable server or invalid
   server certificate cannot prove client revocation. Reconcile external
   effects before a human authorizes dispatch.

## Exercise and evidence

On 2026-12-23 used the checkout at 03aad7f and the test helpers in
tests/broker/test_secure_nats.py with a disposable NATS 2.10.29 server
on loopback. Generated two separate temporary issuers with issue_certs.
The following order deliberately probes a hazardous transition using
synthetic PINGs. Only perform this experiment in an isolated lab.

- Start a private broker with broker_config for LINKS and the first
  certificate set. Confirm alpha can send to beta over EDGE.
- Remove CN=alpha from the disposable authorization list. Reload only
  that child process and wait for its reload acknowledgement. Require
  disconnection and rejection of another send through that session.
- Load the second issuer and server certificate and restore both routes.
  Keep the original beta open. Send from a new alpha with the new issuer.
  Check whether the original beta receives that message.
- Remove both identities while keeping authorization enabled. Confirm the
  remaining beta session closes. Restore the reviewed routes and connect
  two new peers. Require delivery. Attempt the retired alpha leaf and key
  with the current server trust root. Check the broker's issuer rejection.

```text
original delivery confirmed
policy reload disconnected retired session and blocked send
old beta session received traffic after CA reload
explicit removal disconnected old beta
new issuer delivery confirmed
retired client connection error SSLError
server confirmed retired issuer refused
```

The asyncio SSL transport also logged warnings about eof_received during
disconnect. The test checks one broker build and does not validate a
cluster, independent hosts or automatic revocation. Retain the stop and
restart requirement in the secure NATS guide.
