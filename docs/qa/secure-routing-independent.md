# Independent QA for secure routing

G5 local verification passed on `fb6bc5d` on 2026-12-24. The test host ran
macOS arm64. A temporary PostgreSQL 17.12 cluster listened only on a private
Unix socket. NATS 2.10.29 listened on loopback with disposable certificates.
The checks used `MAPLE_TEST_POSTGRES=1` with the cluster owner and socket.

## Acceptance and regressions

Python 3.12.16 with pg8000 1.31.8 and nats-py 2.17.0 ran the following suite.

```console
$ python -m pytest -p no:cacheprovider -o addopts='' -q tests/broker/test_secure* tests/durable/test_route_live.py -rs
...........................................                              [100%]
43 passed in 0.69s
```

- Two ordinary Agents exchanged directed Core messages. Removing a grant
  removed discovery in both directions. Both sends failed. A direct publish
  with a still-valid certificate incremented the receiver's refusal count.
- Tests rejected wrong identities, competing configuration, aliases,
  expired or replaced registrations and mismatched workspaces.
- The broker restart closed established clients. A retired leaf failed
  against the replacement issuer and fresh clients exchanged a message.

Python 3.11.18 with pg8000 alone ran the same suite with `-m 'not nats'`.

```text
38 passed, 5 deselected in 0.31s
```

Python 3.8.20 with both optional drivers absent exercised Agent regressions.

```console
$ python -m pytest -o addopts='' -p no:cacheprovider -q tests/agent tests/broker/test_secure_agent.py --tb=short
150 passed, 1 warning in 7.78s
```

Cryptography warned about Python 3.8 support. Pytest-asyncio also emitted
a startup warning about the unset fixture loop scope.

## Independent live stress check

With the same live fixtures, block beta's first PING handler on an event.
Use eight concurrent senders on alpha to enqueue another 127 directed PINGs.
Wait for admission statistics after the batch and each of two more sends.
The final send flushed successfully but beta refused admission at capacity.
A message type containing a newline returned an error on alpha. Release
the handler and stop both Agents. Observed queue sizes and counts follow.

```text
127 {'delivered': 128, 'refused': 0}
128 {'delivered': 129, 'refused': 0}
128 {'delivered': 129, 'refused': 1}
undrained 0 0
```

No blocking defect surfaced in these checks. The result covers the local
routing suite and Agent compatibility. Cross-host checks, full repository
regression and the independent security verdict are separate.
