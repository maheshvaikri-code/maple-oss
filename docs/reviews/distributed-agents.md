# G4 review · Distributed agents

Code Reviewer · 2026-12-22 · d07093a and staged changes

Reviewed the [brief](../briefs/distributed-agents.md), [plan](../plans/distributed-agents.md),
[ADR-170](../adr/170-nats-backpressure-and-the-send-contract.md) and [ADR-171](../adr/171-distributed-agent-requests.md).

## Findings

**[BLOCKER] AC3 · Resolved in the revised staged diff.** In `maple/agent/agent.py`, the request
waits for the worker's presence but the worker can still be missing the
caller's beacon. At `maple/broker/nats_broker.py:469` the worker then
dead-letters the only reply. Ensure the worker has a return route before
sending the reply and add a caller-first regression without resending the
request.

## Scope

The approved change to the pre-connect assertion checks admission, overflow
and queue contents. The live FIFO test verifies the received envelopes.
Startup handles transport error results before registry activation. The
distributed waiter checks both peers and correlation under one lock,
rejects active duplicates and cleans up in a finally block. The example
checks reply contents and the README describes trust and delivery limits.

## Initial evidence

Loopback NATS 2.10.29 on port 24533. Starting the caller, flushing its NATS
connection, starting the worker and immediately requesting ECHO gave the
following output excerpt.

```text
No agent is serving 'caller'; message dead-lettered rather than published.
reply False worker dead letters 1
```

```text
$ python -m pytest -q tests/agent/test_distributed_requests.py tests/broker/test_nats_broker.py
============================== 13 passed in 4.43s ==============================
$ python -m pytest -o addopts='' -q -m nats tests/integration/test_nats_live.py -k 'preconnect_messages or distributed_agents'
No agent is serving 'caller-a659f4d19f9f4edd93a1b510e4e332e9'; message dead-lettered rather than published.
FAILED tests/integration/test_nats_live.py::test_distributed_agents_exchange_reply_across_processes
1 failed, 1 passed, 18 deselected in 8.58s
```

## Recheck and verdict

**Pass.** The revised agent (blob `ed956e4`) waits up to two heartbeat
intervals for the return route before sending a correlated reply. This can
occupy the worker's handler thread while the caller is missing. The caller
retains its own deadline. The new live regression flushes the initial
beacon before starting the worker and checks for exactly one invocation.
The original probe and separate-process test both succeeded on recheck.

```text
reply True worker dead letters 0
$ python -m pytest -o addopts='' -q -m nats tests/integration/test_nats_live.py -k 'preconnect_messages or distributed_agents or worker_joins'
...                                                                      [100%]
3 passed, 18 deselected in 1.76s
$ python -m pytest -o addopts='' -q tests/agent/test_distributed_requests.py tests/broker/test_nats_broker.py
.............                                                            [100%]
13 passed in 0.36s
```
