# G4 review of durable qualification follow-up

Code Reviewer · 2026-12-23 · Working diff from `ee2c3c3`, including the new NATS, registration and ticket tests. Reviewed against the [brief](../briefs/durable-runtime.md) and [release gates](../plans/durable-runtime.md).

## Findings

**[MAJOR] Resolved — maple/broker/nats_broker.py, connect and _replay_subscriptions (228–231, 267–271).** Fresh client restoration can report success without restoring the local agent. The replay loop discards a failed subscribe result. The heartbeat can also drain while a subscription is pending. An offline message for the local agent can leave the queue before the fresh client subscribes. Core NATS cannot replay that message. Check each replay result, hold all drains until replay completes, and close the partial connection on error while retaining pending requests and queued messages. Cover both failure and delayed subscription, then check a successful retry.

Two isolated probes used connected AsyncMock clients, a pre-registered lab agent, a disconnect, a queued PING for lab and a fresh connect. Setting the second client's subscribe side effects to `[AsyncMock(), ConnectionResetError()]` produced

```text
NATS subscribe error: {'errorType': 'NATS_SUBSCRIBE_ERROR', 'message': 'Failed to subscribe: ', 'details': {'agentId': 'lab'}}
success True subscriptions [] delivered 1
```

Yielding once with `await asyncio.sleep(0)` before returning the fresh agent subscription produced

```text
before subscription established, delivered 1
```

## Scope and execution

The benchmark checks exact nearest ranks before display rounding and rejects invalid or retried samples. The PostgreSQL cases cover stale identities and uncertainty after approval. The drill checks a second outage and fresh connection. No running labs were accessed. PostgreSQL-backed cases and live restart verification remain with G5. Include operator documentation and changelog updates before release.

```text
$ python -m pytest -q -o addopts='' tests/broker/test_nats_recovery.py tests/durable/test_load_harness.py -m 'not durable'
..............................                                           [100%]
30 passed, 2 deselected in 0.09s
```

## Replay recheck

The connection now defers queue draining until all pending agent subscriptions are live, tears down failed clients and propagates cancellation. The original failure and delayed-subscribe probes now produce

```text
success False subscriptions [] delivered 0
before subscription established, delivered 0
success True subscriptions ['lab'] delivered 1
```

The same pytest command including the new failure and cancellation regressions produced

```text
................................                                         [100%]
32 passed, 2 deselected in 0.08s
```

**[MAJOR] Resolved — maple/broker/nats_broker.py, connect, running guard.** The new early success path checks the broker flag even after nats-py closes an exhausted client. The installed nats-py calls close on NoServersError during reconnect. In the same two-client fixture, setting old.is_connected to False and old.is_closed to True after connection, then calling connect again, produced

```text
closed reconnect True connected False
```

Only report immediate success when connected. Distinguish active automatic recovery from a terminal closure and clean up the latter before re-establishing the client.

## Connection state recheck

The async guard now distinguishes a live connection, active automatic recovery and an exhausted client. The synchronous wrapper delegates to that guard. Before the fix the focused regression produced

```text
FAILED tests/broker/test_nats_recovery.py::test_connect_reports_only_live_client
1 failed in 0.06s
```

Repeating the closed-client probe and independently exercising the synchronous wrapper with the same pair of injected clients produced

```text
closed reconnect True connected True
fresh True subscriptions ['lab']
sync reconnect refused True
sync fresh True True subscriptions ['lab']
```

The same offline pytest command with both new regressions produced

```text
..................................                                       [100%]
34 passed, 2 deselected in 0.09s
```

## Verdict

G4 pass for this qualification slice. Both major findings resolved in the working tree. Live verification remains with G5.
