# State continuity · Local verification

Source ac2585c on macOS arm64, private PostgreSQL 17, synthetic records.
See [brief](../briefs/state-continuity.md), [code review](../reviews/state-continuity.md),
[independent QA](state-continuity-independent.md) and
[security review](state-continuity-security.md). The [kit guide](../state-continuity.md)
describes how to reproduce the recovery test.

| ID | Observed |
| --- | --- |
| SC1 | A second database login recovered ordered turns and facts. Conflicting turn IDs, stale writes and full transcripts left committed state intact. |
| SC2 | Requests survived lost responses. Concurrent submissions and replies converged or returned conflicts. The same key in another workspace produced an independent request. Both access paths rejected malformed UUIDs. |
| SC3 | A rule for an active owner did nothing. After grant removal the successor acquired the checkpoint. Suspension, an intervening handoff and a concurrent regrant prevented inappropriate takeover. |
| SC4 | Three fresh process lifetimes recovered the conversation, fact, checkpoint and reply. A second drill stopped the original synthetic server and restored a copy before starting the successor. Access remained revoked and the original request ID matched. |

## Package checks

Verified the ZIP and its SHA-256 manifest before installing in a new Python
3.12 environment. The base wheel imported all three modules before driver
installation. Extracted only tests, tooling and pytest configuration from
the source archive for the external run. Repeated the standalone drill
and then all 23 tests using the installed package. The drill is included
in the 23. No test count here should be added to the repository total.

```text
./maple_oss-2.3.0.dev0+gac2585c-py3-none-any.whl: OK
./maple_oss-2.3.0.dev0+gac2585c.tar.gz: OK
./source.tar.gz: OK
MAPLE v2.3.0.dev0+gac2585c
1 passed in 2.35s
23 passed in 4.49s
```

Installed the source distribution separately. An attempted database call
without the optional driver produced DURABLE_DRIVER_MISSING. With the
driver, the same suite passed. The next lines are the source distribution
run on 3.12, the checkout on 3.11 and collection only on 3.8.

```text
23 passed in 4.48s
23 passed in 4.16s
23 tests collected in 0.03s
```

## Static checks

Black, isort, Flake8, mypy, Bandit on the new runtime paths, pip check
and local pip-audit. The audit excluded the editable distribution. Pytest
reported an unset default asyncio fixture loop scope. The durable driver
requires Python 3.11 or newer.

```text
All done! ✨ 🍰 ✨
7 files would be left unchanged.
0
Success: no issues found in 130 source files
Success: no issues found in 4 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Grant contention probe

In a separate disposable PostgreSQL cluster, inserted one synthetic
coordination version and one enabled rule per key using generate_series.
One active owner and one successor held valid grants. No takeover was
eligible. After ANALYZE and one warm-up, timed ten recover calls at each
size, including local connections, with perf_counter. In one extra scan,
a second session observed the shared grants lock in pg_locks and timed
a same-value grant update in another workspace. The update time includes
execution and any lock wait. The full regression lab ran concurrently.

```text
rules 100 empty scans 10 median ms 2.52 max ms 2.79
rules 1000 empty scans 10 median ms 2.15 max ms 2.43
rules 10000 empty scans 10 median ms 4.45 max ms 4.94
other workspace grant update ms after observing lock 2.88
overlapping scan ms 4.61
```

This measures one local workload with shallow histories. It does not bound
waits under concurrent revocations, slower storage or long transactions.
Keep grant latency and interrupted scan reconciliation as deployment gates.

## Concurrent takeover and interrupted polling

A second local probe populated 10,000 rules and ten unchanged versions
per checkpoint in a fresh private cluster. Four recovery calls waited on
the same uncommitted grant change, confirmed through pg_locks. After
commit each worker used a separate connection as the designated successor.

The initial probe incorrectly assumed the first four calls and another
100 rounds of four calls would suffice. A 32-key page is a maximum.
Parallel scans can observe the same candidates before another commits.
Locked rows may be skipped and conflicting inserts return no new key.
The test's fixed budget ran out and the assertion failed.

```text
first four scans 128 distinct 128
ten versions per key, four pollers, distinct recoveries 7737 seconds 3.669
Traceback (most recent call last):
  File "<stdin>", line 71, in <module>
AssertionError
```

The lab shut down. Restarted the same data directory, loaded the committed
version-11 keys and compared the count with the prior observation. Continued
polling with the same four workers and rejected duplicate keys both within
and across rounds. Checked equality with the complete expected key set
and counted all stored successor revisions above 10.

```text
retained before restart continuation 7737
additional rounds including final empty 32 cumulative distinct transfers 10000
transfers, unique items, max version (10000, 10000, 11)
```

A fixed number of calls does not establish recovery. Reconcile the expected
key set with the authority and continue bounded polling with backoff while
eligible work remains. Never repeat external effects based only on a key.
This probe measured transfer records with tiny payloads and one grant
change. It gives no throughput guarantee or general failover result.

## Frozen regression

Ran python -m pytest tests -q -o addopts= -rs --tb=short from the ac2585c
archive with isolated PostgreSQL 17, live loopback NATS and the Harness
drill enabled. Separate environments covered missing-driver checks and the
Core suite with Protobuf. Two policy checks apply only to enforcing
transports. The secure channel has dedicated enforcement tests.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
2966 passed, 7 skipped, 5 subtests passed in 315.10s (0:05:15)
5 passed in 0.02s
51 passed in 0.05s
```
