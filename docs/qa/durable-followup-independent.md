# Independent G5 QA · durable runtime follow-up

**2026-12-23 · QA Engineer · PASS for the local follow-up** against the [brief](../briefs/durable-runtime.md). Security has a [separate review](durable-followup-security.md). Release remains open. This run covers one macOS arm64 machine, Python 3.12.16, PostgreSQL 17.12 and Core NATS v2.10.29. It does not establish sustained throughput, host failover, backup recovery or clean-install timing.

Candidate based on `ee2c3c3`. File digests from `shasum` include untracked tests.

```text
3f6bc232364d52eb9f01fd5cd986bf9a212ba39c  benchmarks/durable_load.py
975f0795c222e95e032f6e4353e01fe2a53da6f4  maple/broker/nats_broker.py
d8e33566615e5bcd73fb3adc3f5773c91cfa5e4e  tests/durable/test_load_harness.py
90ba567a124743387d5cb686f02b54dc6e1dd035  tools/nats_restart_drill.py
98666fc81bc2849cff9f0900c93223c64d34954f  tests/broker/test_nats_recovery.py
ed69a81b0d7f7922ad0b4c1aa43626861ad269da  tests/durable/test_recovery_scenarios.py
b4633d9bf8b471eb4a20cc877fbdff6cb2de1bb8  tests/durable/test_registration_lifecycle.py
```

## Checks and evidence

Each database run used a new private directory, local socket only, host login rejected and automatic fast shutdown. NATS ran on disposable loopback ports. Commands below use the corresponding lab environment. Outputs are excerpts.

| Brief | Execution and observed outcome |
| --- | --- |
| A1–A2 | Durable suite checked receipt replay, conflicts, failed commit acknowledgement, version pinning, replacement and stale completion. Revoking one capability fenced the old lease. Re-registration could not bypass recovery. |
| A3–A4 | Crash and lost acknowledgement tests checked keyed and opaque tickets. Re-submission preserved the paused history, approval and uncertainty. The replacement made no second call. Resolution respected cancellation and allowed the uncancelled workflow to finish. |
| A5–A6 | Database socket loss and worker crashes ran separately from broker restarts. The live drill isolated an invalid message, drained queued traffic in order and restored a subscription on a new client. In-memory, file and NATS broker conformance ran together. |

```text
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
183 passed in 9.84s

$ python -m pytest tests/broker -o addopts= -q --tb=short -rs
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
267 passed, 4 skipped in 20.72s

$ python -m tools.nats_restart_drill
one invalid message isolated, three queued messages received in order
reconnect stopped, fresh client received the fourth message
```

The first broker suite invocation lacked the disposable server URL and was interrupted while connecting. The completed run supplied `MAPLE_NATS_URL` from a new loopback server. The restart drill passed twice on the corrected broker. Pytest emitted a warning about unset `asyncio_default_fixture_loop_scope`.

## Reproduced defect and recheck

During development, a failed subscription replay returned success and cancellation left the broker running. The paired regression cases in `test_incomplete_replay_preserves_queue` failed before the fix. The same command on the corrected candidate checked client closure, no premature publish, and two deliveries after successful reconnection. The focused suite overlaps both suites above.

```text
$ python -m pytest tests/durable/test_recovery_scenarios.py tests/durable/test_registration_lifecycle.py tests/durable/test_load_harness.py tests/broker/test_nats_recovery.py -o addopts= -q --tb=short -rs
2 failed, 37 passed in 1.03s
```

After correction on a fresh cluster

```text
39 passed in 1.01s
```

During the final broker edit, the two new sync and async reconnect tests both detected false success on the previous implementation. Two source inspection checks also read the wrong methods while the on-disk file changed during execution (`4 failed, 263 passed, 4 skipped in 20.50s`). The final stable broker suite above passed both checks and both regressions. The final focused run also passed.

```text
$ python -m pytest tests/broker/test_nats_recovery.py -o addopts= -q --tb=short -rs
8 passed in 0.06s
```

## Latency and accounting

On a newly installed schema, `python -m benchmarks.durable_load --seconds 4` exited zero with eight workers, 25 submissions/s and 50 ms steps. Selected JSON fields follow.

```text
"calls": 100
"missed": 0
"ready_to_start_ms": {"p50": 15.509, "p95": 41.595, "p99": 44.348}
"receipt_ms": {"p50": 4.085, "p95": 5.517, "p99": 7.581}
"scheduled": 100
"succeeded": 100
```

The harness tests also rejected negative, infinite and NaN delays and retried tasks. Synthetic 100-row samples allowed five receipts at 250 ms and one start at 2,000 ms. One more at either threshold failed the reference profile. The four-second smoke run leaves the 24-hour soak outstanding.
