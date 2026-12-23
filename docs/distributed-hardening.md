# MAPLE distributed development kit

Use Python 3.12 in a fresh virtual environment for this local preview.
The archive includes a Python wheel, source distribution, a checkout of
the tested source in source.tar.gz, and the guides below. Install the
wheel in the extracted directory and run the in-process tracing and replay
example. It requires no broker or database server.

```sh
shasum -a 256 -c SHA256SUMS
python -m pip install ./*.whl
python quickstart.py
```

The script exits silently after checking that a trace crosses serialization
and a replayed evaluation counts once after reopening the collector.

## Connect two workers

1. Use [Secure NATS](secure-nats.md) for directed, live notifications.
   Each participant needs its own certificate and a trusted broker with
   the exact generated permissions. The existing Agent NATS factory
   continues to refuse security controls. Install the existing nats extra
   for secure sessions. A connected peer can miss a message on failure.
2. Use [coordination](coordination.md) for shared state. Install the durable
   extra and provision separate database identities. Bind each transport
   identity to its expected database login through trusted configuration.
   Transfer ownership in PostgreSQL before sending a notification. Carry
   only a checkpoint key and its version. The recipient must read the
   authority and check its current owner and version before acting.
3. If a notice is lost, look up the known key in PostgreSQL. If work is
   already transferred, the old owner must not repeat it. A database
   fence protects checkpoint writes. External effects need a separate
   idempotency or reconciliation policy.
4. Use [remote monitoring](distributed-monitoring.md) for spans and
   sequenced pass/fail reports. Save the result at the producer before
   sending. If a receipt is lost, retry the same sequence with the same
   outcome. Map producer identity from the authenticated link.
5. Use [readiness reports](durable-readiness.md) before manual recovery
   or archive review. These tools cannot promote a database or delete data.

## Reproduce the integrated test

The full checkout includes tests and tooling outside the Python source
distribution. Extract source.tar.gz into a new directory. Use a disposable
PostgreSQL 17 cluster with a private socket and the test-only variables in
`.github/workflows/durable.yml`. Never point these tests at a real database.
Install the checkout's dev, durable and nats extras and put nats-server
2.10.29 on PATH. Run from the checkout root.

```sh
python -m pytest -o addopts= -q -rs tests/durable/test_secure_handoff.py
```

Require one pass with no skips. The test starts its own loopback TLS
broker, transfers a checkpoint, rejects a stale worker and replays the
result after reopening the ledger. Separate tests cover recovery and
permissions. No independent-host, automatic failover, exactly-once
delivery or production availability claim is made.
