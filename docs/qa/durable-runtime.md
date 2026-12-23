# Distributed durability pilot · 2026-12-23

[Guide](../durable-runtime.md) · [Brief](../briefs/durable-runtime.md) ·
[G4 findings and recheck](../reviews/durable-runtime.md) · [Independent G5](durable-independent.md) ·
[Security](durable-security.md) · [Release status](../releases/durable-runtime.md)

## Verdict

Local synthetic recovery passed. The optional workflow runtime is usable
with separate clients and workers. The existing local defaults and NATS
request path have no implicit durable admission. No hosted service was used.

| Brief | Evidence | Boundary |
|---|---|---|
| A1 | 10,000 calls reconciled against an external SQLite ledger, 7,000 unique runs, zero missed. Capacity and same-key conflict races covered. | Lost responses simulated by discarding receipts. |
| A2 | [Lease drill](durable-failover.md) recovered two batches of 100 lost leases. The mixed-version test lost branch b after claim and recovered it without reissuing completed branch a. | Withheld renewal or forced expiry, one machine. |
| A3 | Real worker exit before claim, after intent, after provider commit and after completion. [Independent demo](durable-independent.md) verified keyed and opaque outcomes. | Local SQLite provider. Keyed retry relies on provider enforcement. |
| A4 | Stale and self approval denial, racing cancellation, expiry, revocation, authorized resolution and explicit next_action. [TLS drill](durable-tls.md) verified login separation and refusal paths. | TLS over loopback. Operator must verify evidence independently. |
| A5 | [Cold restore](durable-restore.md) matched 2/2 receipts. CLI echo processed three submissions through a NATS stop and restart, drained on SIGTERM and withdrew. | Workers withheld during restore. Follow-up [synchronous standby](durable-replication.md) and [worker isolation](durable-partition.md) drills passed on one host. |
| A6 | Clean wheel installed with and without the optional driver. Separate live transport regression. Ticket commands executed outside checkout on the installed wheel. | Python 3.12 on Darwin arm64. No independent novice timing. |

## Execution records

Python 3.12.16, pg8000 1.31.8, PostgreSQL 17.12 on a private socket,
16 GiB RAM. Worktree through 456351a during broader regression, final
runtime at 9860b6c. The final targeted suite includes later regression
cases. The runs overlap and must not be added together.

```text
$ python -m pytest -q -m "not nats" -o addopts= tests --tb=short -rs
2509 passed, 6 skipped, 42 deselected, 5 subtests passed in 263.74s (0:04:23)
$ python -m pytest tests/integration tests/broker/test_broker_conformance.py -m nats -o addopts= -q -rs --tb=short
41 passed, 1 skipped, 59 deselected in 28.90s
$ python -m pytest -o addopts= -q tests/broker/test_broker_config_fidelity.py::TestTransportFailsFast
5 passed in 0.02s
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
133 passed in 10.12s
$ mypy maple --ignore-missing-imports
Success: no issues found in 113 source files
```

Two missing-driver paths skipped in the full environment were exercised
in the locked environment without NATS. Three protobuf tests lacked the
optional package. A broker policy check skipped on each transport that
does not advertise enforcement. Dedicated PostgreSQL checks had zero skips.
pytest-asyncio warned about the unset default fixture loop scope. Black,
isort, Flake8, targeted Bandit and the isolated dependency audit passed.
The newer mypy needed callback type preservation and narrowing of initialized
resource preferences. Focused resource and retrieval coverage reported
`200 passed, 618 deselected in 1.21s`.

The NATS 2.10.29 isolation check used a live loopback server with INFO
verified on each startup, a separate maple durable worker and no wakeups.
A fresh submission was issued at each phase. This checks broker independence
of the durable queue. It does not measure live Core NATS redelivery.

```text
{"processed": 3}
online succeeded
offline succeeded
restarted succeeded
drain, registration withdrawal and receipt accounting {'active_runs': 0, 'live_agents': 0, 'ready_depth': 0, 'expired_leases': 0, 'retry_exhausted': 0, 'awaiting_approval': 0, 'unresolved_effects': 0, 'oldest_approval_seconds': 0, 'oldest_eligible_seconds': 0}
```

## Load and limits

Eight worker threads on one host. Deterministic 4 KiB payloads. No random
workload seed. The count run used zero simulated handler delay. The timed
run used 50 ms. The 60-second profile met both latency targets. These
samples do not establish saturation or sustained 24-hour throughput.

```text
$ python -m benchmarks.durable_load --count 10000 --step-ms 0
{"admission_seconds": 38.282, "calls": 10000, "ledger": "/var/folders/zv/xd477xj1197538rt1bhn8f7m0000gn/T/load_e0e531d28226472e802a92dc53cb6ea0n0kszdmu/ledger.sqlite", "missed": 0, "mix": {"conflict": 1000, "duplicate": 1000, "lost": 1000, "new": 6000, "recover": 1000}, "ready_to_start_ms": {"p50": 19.215, "p95": 48.148, "p99": 76.338}, "receipt_ms": {"p50": 3.788, "p95": 6.248, "p99": 8.098}, "runs_per_second": 181.862, "scheduled": 10000, "settings": {"count": 10000, "drain_seconds": 300, "rate": 25, "seconds": null, "step_ms": 0, "workers": 8}, "submissions_per_second": 261.221, "succeeded": 7000, "total_seconds": 38.491, "workspace": "load_e0e531d28226472e802a92dc53cb6ea0"}
$ python -m benchmarks.durable_load --seconds 60 --rate 25 --workers 8
{"admission_seconds": 60.007, "calls": 1500, "ledger": "/var/folders/zv/xd477xj1197538rt1bhn8f7m0000gn/T/load_be11a86002f24f35993e5c26be2968c5jov2qzk6/ledger.sqlite", "missed": 0, "mix": {"new": 1500}, "ready_to_start_ms": {"p50": 12.149, "p95": 38.813, "p99": 45.466}, "receipt_ms": {"p50": 3.726, "p95": 5.166, "p99": 6.182}, "runs_per_second": 24.908, "scheduled": 1500, "settings": {"count": 10000, "drain_seconds": 300, "rate": 25, "seconds": 60, "step_ms": 50, "workers": 8}, "submissions_per_second": 24.997, "succeeded": 1500, "total_seconds": 60.221, "workspace": "load_be11a86002f24f35993e5c26be2968c5"}
```

The [light soak](durable-soak.md) began on a separate private PostgreSQL
instance with the runtime at 456351a. Its 24-hour result is pending. It
exercises one request per minute. A full-rate soak would create 2,160,000
runs at 25/s. Use a dedicated capacity-tested environment for that workload.

Remaining tests include physical network partitions, replica loss during
commit, mixed schema versions, retention and deletion recovery, fairness
under sustained contention, stale-refusal counters, and independent hosts.
Temporal CLI was unavailable in the lab. No comparison run with Temporal,
LangGraph or CrewAI and no competitive ranking. The next lab should replay
the same ticket and failure points against a controlled comparator.

## Recovery follow-up on 3997834 · 2026-12-23

The [standby](durable-replication.md) and [worker isolation](durable-partition.md)
checks are now mandatory steps of the durable workflow. Both ran locally
under the locked CI dependencies. The hosted workflow has yet to run.
The isolated suite used a separate fresh database and issued an asyncio
fixture-scope deprecation warning.

```text
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
133 passed in 10.30s
```

Black, isort, Flake8 and mypy passed on the changed Python files after
shortening one line and annotating the dispatch ledger. [G4](../reviews/durable-recovery.md)
and [G5 security](durable-recovery-security.md) found no blockers for the
local labs. [Independent QA](durable-recovery-independent.md) covers both
drills. The primary and standby use separate data directories on one
machine. Keep the separate 24-hour check open until its final audit event.
The next failure scenario is losing synchronous replication during commit.
