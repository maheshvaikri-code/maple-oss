# NATS queued delivery after reconnect

2026-12-23 · [ADR-170](../adr/170-nats-backpressure-and-the-send-contract.md)
· [Restart drill](../../tools/nats_restart_drill.py)

The initial callback reported reconnection without draining. A publisher
could also suspend with the head still queued while a second sender tried
to publish that same head. Serialization errors were retried indefinitely.
The new regression tests observed these failures before the fix.

```text
E   AssertionError: Expected publish to have been awaited once. Awaited 0 times.
E   asyncio.exceptions.CancelledError
E   TimeoutError
E   assert [] == [Message(type...receiver=two)]
```

The transport now allows one active drain on the broker loop. A second
sender appends within the same queue bound. Reconnect reannounces presence
and drains pending sends. Heartbeats retry transient errors even if every
slot is occupied. A bad envelope, invalid subject or driver payload-limit
refusal leaves the queue through the undeliverable handler and increments
its counter. Core NATS can still lose or duplicate messages. Server handoff
does not certify subscriber delivery.

Run with the NATS extra and nats-server on PATH. The drill starts a
loopback server, subscribes the client, stops that server, queues one
invalid and three valid messages, then starts a new server on the same
port. No further sends trigger the recovery. The logged disconnect and
undeliverable warning are deliberate.

```text
$ python -m tools.nats_restart_drill
NATS error: UnexpectedEOF
NATS disconnected - attempting to reconnect...
NATS message for 'lab' could not be delivered
one invalid message isolated, three queued messages received in order
```

Verified locally with NATS server 2.10.29 on macOS. The minimum driver
version 2.6.0 was checked by inspecting the SHA-256 verified PyPI source
archive for the two exception classes. Only the current installed driver
was exercised against the server. Security policy refusals remain in place.

## Shutdown and explicit reconnection · December 23

The follow-up [G4 review](../reviews/durable-followup.md) caught a race
between heartbeat and subscription replay. A failed or interrupted replay
now retires the client before queued agent messages can drain. Explicit
shutdown closes the underlying client even during a reconnect loop.
A subsequent async connect restores pending agent handlers. When a driver
has exhausted its retries, connect starts a fresh client. During active
retries it reports a connection error. [Offline scenarios](../../tests/broker/test_nats_recovery.py)
include concurrent admission during a suspended replay, cancellation,
capacity, FIFO and both connection interfaces.

The expanded live drill stopped the server twice. The second stop forced
driver reconnection before shutdown. The fresh client restored the agent
and drained the next queued send.

```text
NATS error: UnexpectedEOF
NATS disconnected - attempting to reconnect...
NATS message for 'lab' could not be delivered
NATS error: UnexpectedEOF
NATS disconnected - attempting to reconnect...
one invalid message isolated, three queued messages received in order
reconnect stopped, fresh client received the fourth message
```
