# G5 QA · NATS agent construction

Python 3.9.6, base `b693e53`, staged blobs `c288d75` (Agent), `749be5b`
(NATS), `2977ae4` (manager), `ac3c46c` (construction tests).

**Construction criteria pass. Broker regression gate blocked.**

## Offline construction

The refusal preserved the broker and control names. A missing driver took
priority over policy rejection. URLs retained case, user and port, and the
captured initialization logs omitted the username.

```text
$ python -m pytest -o addopts= -q tests/broker/test_nats_agent_construction.py
.....                                                                    [100%]
5 passed in 0.03s
```

An independent probe made Thread.start raise on any attempt while testing
require_links, strict_link_policy and separation_policy individually. It then
constructed and disconnected an agent for every casing of the NATS scheme,
checking the configured server against the complete input URL.

```text
3 refusals before Thread.start
16 scheme variants preserved
```

## Regression

```text
$ python -m pytest -o addopts= -m 'not nats' -q tests/broker
>       assert result.is_err()
E       AttributeError: 'str' object has no attribute 'is_err'

tests/broker/test_nats_broker.py:34: AttributeError
=========================== short test summary info ============================
FAILED tests/broker/test_nats_broker.py::test_nats_send_fails_closed_without_connection
1 failed, 230 passed, 3 skipped, 21 deselected in 19.77s
```

The same test failed alone and with the original NATS module loaded from
`git show b693e53:maple/broker/nats_broker.py`. The test expects a disconnected
send to return an error Result. The existing implementation queues the message
and returns its ID. Return to G3 to reconcile the test with ADR-170.
The full suite, live broker and security checks are separate.

## Final checks after the security review

The initial full run with the optional driver installed, before adding the
two connection diagnostic cases, reported the same failure.

```text
FAILED tests/broker/test_nats_broker.py::test_nats_send_fails_closed_without_connection
1 failed, 2368 passed, 6 skipped, 39 deselected, 1 warning in 267.75s (0:04:27)
```

Final construction tests, Black, Flake8 and mypy output follows. isort
exited 0 without output.

```text
7 passed in 0.03s
108 files would be left unchanged.
0
Success: no issues found in 107 source files
```

Live suite with NATS Server 2.10.29 on loopback port 24223

```text
SKIPPED [1] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
38 passed, 1 skipped, 59 deselected in 25.98s
```

An independent subscriber on port 24224 received the complete message
queued through the agent's broker before connection. The producer used
`NaTs://127.0.0.1:24224`. The decoded payload equalled `msg.to_dict()`.

```text
Before connect {'delivered': 0, 'undeliverable': 0, 'refused': 0, 'subscribedAgents': 0, 'connected': False}
Exact message received on port 24224 {'delivered': 1, 'undeliverable': 0, 'refused': 0, 'subscribedAgents': 0, 'connected': True}
```

Final broker and agent regression run

```text
$ python -m pytest -o addopts= -m "not nats" -q tests/broker tests/agent --tb=line
FAILED tests/broker/test_nats_broker.py::test_nats_send_fails_closed_without_connection
1 failed, 358 passed, 3 skipped, 21 deselected in 27.39s
```

## Resolution

The user approved ADR-170 queueing and replacement of the obsolete rejection
assertion. The offline test now checks exact ID, overflow, retained head and
counters. A live subscription verifies both messages after connection.

```text
3 passed in 0.09s
359 passed, 3 skipped, 21 deselected in 26.62s
```

The broker regression blocker above is resolved.
