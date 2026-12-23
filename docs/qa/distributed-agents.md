# Distributed agents · G5 QA

Independent offline verification on Python 3.9.6, base `c8ed917` including
`d07093a`, staged Agent blob `c79243ea` and NATS broker blob `792a00df`.

## Acceptance checks

| AC | Executed check | Result |
| --- | --- | --- |
| 1 | With capacity one, the first send stays queued, the second raises QUEUE_FULL and counters reflect one refusal and zero deliveries. | Passed offline. FIFO delivery requires the live suite. |
| 2 | Connect and subscribe failures on a fake transport and the NATS adapter with mocked async failures. | Passed. No running agent or surviving NATS loop thread. |
| 3 | Two concurrent calls receive replies in reverse order. | Passed offline. Separate processes and immediate discovery require the live suite. |
| 4 | Duplicate and malformed IDs, wrong sender, unrelated handler, offline and post-send timeouts, send exception and shutdown during a call. | Passed. Waiters released. |
| 5 | Ran example help and checked both terminal commands, trust assumptions and delivery limits in README. | Passed for documentation. Live example covered separately. |

An additional in-process probe sent a wrong-recipient reply carrying a
distinct payload before the correct reply, using the test transport and
correlation keys of one Unicode character and 100,000 ASCII characters.
Both calls returned only the correct payload. The unrelated PONGs went to
normal dispatch with no registered handler.

```text
No handler found for message type PONG
No handler found for message type PONG
wrong recipient ignored, correct reply received, key length 1
wrong recipient ignored, correct reply received, key length 100000
```

## Regression evidence

```text
$ python -m pytest -o addopts= -q -m 'not nats' tests/agent tests/broker
370 passed, 3 skipped, 21 deselected in 26.89s
$ python -m pytest -o addopts= -q tests/agent/test_distributed_requests.py tests/broker/test_nats_broker.py
13 passed in 0.36s
$ python examples/distributed_agents.py --help
usage: distributed_agents.py [-h] [--worker-id WORKER_ID] {worker,requester}
```

**Offline QA passed.** No defect reproduced in these checks. The second
command explicitly exercised the focused files with no skips. Live NATS,
full regression and security sign-off are separate checks. No physical
multi-host run was performed.

## Integrated verification and failure investigation

The initial one-server example passed, but starting the worker after the
caller exposed a missing reverse route on a local two-server cluster. A
deterministic live test flushes the caller's beacon before worker startup.
Before the fix the worker discarded its response. Waiting for the return
route resolved both startup orders without repeating the request.

```text
No agent is serving 'caller'; message dead-lettered rather than published.
FAILED tests/integration/test_nats_live.py::test_worker_joins_after_callers_initial_beacon
1 failed, 20 deselected in 5.10s
```

The first full pass overlapped source changes. Python's inspect.getsource
returned the body of connect for a loaded disconnect method. A separate
clock guard correctly rejected time.monotonic in the duration module.
The implementation now uses time.perf_counter per ADR-163. Kept both
checks and ran them with the distributed unit tests.

```text
34 passed in 0.41s
```

### Live NATS Server 2.10.29

```text
$ python -m pytest tests/integration tests/broker/test_broker_conformance.py -m nats -q -o addopts= -rs --tb=short
SKIPPED [1] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
41 passed, 1 skipped, 59 deselected in 27.79s
```

### Routed cluster

[Two-server setup](../distributed-agents.md), both servers on loopback.
The first probe ran the two example commands. The second started a caller
on east before a worker subprocess on west, submitted 64 calls through
eight threads sharing a single Agent, and checked every sender, receiver,
sequence payload and correlation ID. The pending request table was empty on
completion. This exercises two server processes and two agent processes on
one machine. No physical multi-host test or throughput claim.

```text
echo-worker replied: Hello, MAPLE!
64 distinct replies, 8 concurrent callers, 0 pending requests
```

### Final offline and static checks

```text
$ python -m pytest -q -o addopts= -m 'not nats' tests --tb=short -rs
2382 passed, 6 skipped, 42 deselected, 1 warning in 269.56s (0:04:29)
```

Two missing-driver probes were inapplicable with the driver present, one
security enforcement test required an enforcing transport and three tests
required optional protobuf. urllib3 warned about the local Python LibreSSL
build. After the full run Black wrapped one return expression. Verified
identical Python AST, reran the clock and distributed agent tests, and ran
Black, isort, Flake8 and mypy. isort and git diff --check exited silently.

```text
111 files would be left unchanged.
0
Success: no issues found in 107 source files
33 passed in 0.42s
```
