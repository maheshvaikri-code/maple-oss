# Durable MAPLE · local qualification

[Plan](../plans/durable-runtime.md) · [A1–A6](durable-runtime.md) ·
[Independent QA](durable-qualification-independent.md) ·
[Code review](../reviews/durable-qualification.md) ·
[Security](durable-qualification-security.md)

## Evidence by decision

| Decision | Evidence and boundary |
| --- | --- |
| Which worker can accept a task? | [Registry and TLS](durable-tls.md) bind database logins to permissions. Expiry removes workers from discovery. The host still supplies worker code and identities. |
| Is the outcome safe to replay? | [Commit loss](durable-commit-loss.md) and [upgrade](durable-upgrade.md) require a compatible submit function and fresh replication confirmation. Older writers must be stopped. |
| Will an external update repeat? | [Temporal and MAPLE](durable-temporal.md) each recovered a keyed action with one provider update. Opaque actions in MAPLE require operator reconciliation. |
| What happens during isolation? | [Worker trials](durable-failover.md), [standby promotion](durable-replication.md) and [cold restore](durable-restore.md) use a single machine. No automatic primary election or independent-host claim. |
| What should operators watch? | [Metrics](durable-metrics.md) and [saturation](durable-saturation.md) show why queue age matters even with fast receipts. [Upgrade](durable-upgrade.md) includes detection and clearing of a stalled queue. |
| Does messaging recover? | The [restart drill](../../tools/nats_restart_drill.py) isolates one invalid envelope and delivers three queued messages in order. Durable workers poll PostgreSQL independently of NATS. |

## Revised writer · December 23

Python 3.12.16 on Darwin arm64, 12 logical CPUs, 16 GiB RAM, PostgreSQL
17.12 via private Unix sockets, default initdb durability, pg8000 1.31.8.
The following runs used the submit function guard in bd694a8. The later
line wrap leaves the concatenated SQL identical. Each used a fresh database
and an external SQLite ledger. Fixed submission order, no randomized seed,
4 KiB synthetic JSON values, eight worker threads, concurrent local labs.


```text
$ python -m benchmarks.durable_load --count 10000 --workers 8 --step-ms 0 --reserve-gib 40
{"admission_seconds": 40.645, "calls": 10000, "ledger": "/tmp/maple-rate.g6hSTfgR/load_aea7a4082cf044e7a1b3da07e8e88ac7a8gh8txs/ledger.sqlite", "missed": 0, "mix": {"conflict": 1000, "duplicate": 1000, "lost": 1000, "new": 6000, "recover": 1000}, "ready_to_start_ms": {"p50": 21.816, "p95": 64.161, "p99": 85.647}, "receipt_ms": {"p50": 4.023, "p95": 6.725, "p99": 8.386}, "runs_per_second": 171.362, "scheduled": 10000, "settings": {"count": 10000, "drain_seconds": 300, "progress_seconds": 0, "rate": 25, "reserve_gib": 40, "seconds": null, "step_ms": 0, "workers": 8}, "submissions_per_second": 246.03, "succeeded": 7000, "total_seconds": 40.849, "workspace": "load_aea7a4082cf044e7a1b3da07e8e88ac7"}
$ python -m benchmarks.durable_load --seconds 120 --rate 25 --workers 8 --step-ms 50 --progress-seconds 60 --reserve-gib 40
{"admission_seconds": 120.004, "calls": 3000, "ledger": "/tmp/maple-rate.rbUQAEhT/load_d884aa83e4e14944946510d433324115gn4ef78x/ledger.sqlite", "missed": 0, "mix": {"new": 3000}, "ready_to_start_ms": {"p50": 12.104, "p95": 39.744, "p99": 52.53}, "receipt_ms": {"p50": 3.896, "p95": 5.841, "p99": 9.328}, "runs_per_second": 24.957, "scheduled": 3000, "settings": {"count": 10000, "drain_seconds": 300, "progress_seconds": 60, "rate": 25, "reserve_gib": 40, "seconds": 120, "step_ms": 50, "workers": 8}, "submissions_per_second": 24.999, "succeeded": 3000, "total_seconds": 120.207, "workspace": "load_d884aa83e4e14944946510d433324115"}
```

## Local verification

The optional dependency audit below supplements the security reviewer's
offline cache. The wider environment audit excludes the editable MAPLE
checkout. These checks cover Python distributions only.

```text
$ python -m pip_audit -r nats-audit.txt --no-deps --disable-pip --strict
No known vulnerabilities found
$ bash finalchecks.sh
All done! ✨ 🍰 ✨
139 files would be left unchanged.
0
Success: no issues found in 113 source files
Success: no issues found in 12 source files
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

The audit input contained nats-py==2.17.0. The local script applied Black,
isort and Flake8 to maple, durable tools, benchmarks, demo and focused tests,
mypy to maple and the benchmark and drill modules, Bandit to maple/durable
and pip-audit --local --skip-editable to the lab.

```text
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
Python 3.11.18  170 passed in 10.86s
Python 3.12.16  170 passed in 9.35s
$ python -m tools.nats_restart_drill
NATS error: UnexpectedEOF
NATS disconnected - attempting to reconnect...
NATS message for 'lab' could not be delivered
one invalid message isolated, three queued messages received in order
```

The Python 3.8.20 base installation also ran the durable tests, workflow
contract and focused broker module without optional services. Only the
supported Python 3.11 and 3.12 labs exercised live durable execution.

```text
80 passed, 98 skipped, 1 warning in 1.02s
```

## Integrated suite

The working tree included the independent isolation benchmark and tests.
These runs overlap. The main suite used a private PostgreSQL cluster and
NATS Server 2.10.29 on loopback. The driver-absent rerun used the locked
CI environment. A separate serialization rerun added the isolated comparator
environment to the end of the module search path for Protobuf 7.37.1.
The two policy skips apply to transports lacking that capability.

```text
$ python -m pytest tests -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
2599 passed, 7 skipped, 5 subtests passed in 289.71s (0:04:49)
$ python -m pytest tests/broker/test_broker_config_fidelity.py::TestTransportFailsFast -o addopts= -q
5 passed in 0.03s
Serialization module with Protobuf
29 passed in 0.05s
```

## Endurance workloads

The [light soak](durable-soak.md) and 25/s run use separate private labs.
The reference workload freezes 64a1e18. It uses the earlier schema marker
and never reinstalls SQL or replays keys. The revised marker is covered by
the downgrade drill and short workloads above. No claim of 24 hours on
the final wheel. An earlier interrupted trial contributes no samples here.
Use the [ledger audit](durable-load-audit.md) on the future frozen candidate.
The following command is reserved for release qualification.

```sh
python -u -m benchmarks.durable_load --seconds 86400 --rate 25 --workers 8 --step-ms 50 --progress-seconds 60 --reserve-gib 40
```

## Follow-up on 58ac086 · December 23

[Review](../reviews/durable-followup.md) · [Independent tests](durable-followup-independent.md) · [Security review](durable-followup-security.md) · [Broker restart](nats-reconnect.md)

Added five lifecycle cases for revoked capabilities, re-registration, lost
provider acknowledgements and replacement workers. Eight broker scenarios
cover cancellation, capacity and subscription restoration. The load harness
now rejects retried tasks and unusable delays. The timed reference profile
fails if p95 receipt or p99 ready-to-start misses its strict target, even
when display rounding hides the difference. These changes leave both
earlier endurance workloads on their original code.

An intermediate integrated run overlapped edits to the broker. It reported
four failures. Both new reconnect assertions exercised the old behavior.
Two source-inspection assertions read unrelated method bodies after line
numbers moved. The following suite ran with the integrated code frozen.
The same seven conditional skips as above apply. No test was disabled.

```text
$ python -m pytest tests -q -o addopts= -rs --tb=short
2620 passed, 7 skipped, 5 subtests passed in 287.36s (0:04:47)
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
Python 3.11.18  183 passed in 11.03s
Python 3.12.16  183 passed in 9.70s
$ python -m benchmarks.durable_load --seconds 120 --rate 25 --workers 8 --step-ms 50 --progress-seconds 60 --reserve-gib 40
{"admission_seconds": 120.003, "calls": 3000, "ledger": "/tmp/maple-rate.cMEkQJ1E/load_0271918a833142af953b5cc0cc94c511qrwbv6kg/ledger.sqlite", "missed": 0, "mix": {"new": 3000}, "ready_to_start_ms": {"p50": 13.05, "p95": 40.447, "p99": 46.288}, "receipt_ms": {"p50": 4.012, "p95": 5.476, "p99": 7.853}, "runs_per_second": 24.956, "scheduled": 3000, "settings": {"count": 10000, "drain_seconds": 300, "progress_seconds": 60, "rate": 25, "reserve_gib": 40, "seconds": 120, "step_ms": 50, "workers": 8}, "submissions_per_second": 24.999, "succeeded": 3000, "total_seconds": 120.213, "workspace": "load_0271918a833142af953b5cc0cc94c511"}
```

## Full-rate run deferred by product owner · December 23

Stopped the 64a1e18 process with SIGINT at 14:23 Central after about
4 h 13 min. PostgreSQL logged a clean shutdown at 14:23:56. Kept the original
lab and opened a separate cold copy with read-only transactions, no workers
and a private socket. Compared every saved SQLite key and run ID with the
authoritative run, task generation, state and echo output. Output below
groups rows by ledger match, run state, task state, generation and matching
output. The audit copy also shut down cleanly.

```text
samples 253 peak active 3 peak lock waiters 0
ledger [('ok',)]
retained IDs 379001
missing 0
Counter({('matched', 'succeeded', 'completed', 1, True): 379001, ('unrecorded', 'succeeded', 'completed', 1, True): 75})
```

All 379,001 persisted IDs matched. PostgreSQL also had 75 successful
runs beyond that ledger. The harness commits SQLite every 100 iterations
and was interrupted during admission. Those additional completions have
no independently saved receipt. This partial observation cannot establish
the 24-hour latency, pacing or drain gates. Do not combine it with another
trial. Rerun the full workload from scratch after development. The
[development check](../plans/durable-runtime.md) uses 120 seconds.

## Packaged verification · 11f5397

The base wheel imported without pg8000. The durable wheel installed its
SQL and reported schema version 1. An extracted kit verified the checksums
and ran its quickstart in a fresh virtual environment with dependencies
cached. Python 3.12.16, PostgreSQL 17.12 and the same single machine.

```text
{"post": 1}
(2, 1)
Recovered one ticket update from two attempts.
waiting for server to shut down.... done
server stopped

real	0m6.918s
user	0m3.495s
sys	0m0.724s
```
