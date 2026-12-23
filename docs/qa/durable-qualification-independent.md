# Independent G5 operator verification

QA Engineer · 2026-12-23 · Local qualification only

Reviewed the [brief](../briefs/durable-runtime.md) and changes since 1821ddb.
Regression snapshot e29fa44 plus working changes. SHA-256 of
`git diff 1821ddb -- maple tests benchmarks tools` was
`1ed44cb617e8eb18f2dfed4f36a02bc82bba4d3dafdc178a78abbef6f6f2b697`.
Additional test file tests/durable/test_failover_drill.py had Git blob
`a2467f3e65b2e4a65a3856a54a69916f2c1e831c`.
Darwin arm64, Python 3.12.16, PostgreSQL 17.12, pg8000 1.31.8,
nats-server 2.10.29 and nats-py 2.17.0. Private Unix sockets and disposable
loopback brokers on one host. All servers started for this review were stopped.

## Acceptance checks

| Brief | Operator check | Observation |
| --- | --- | --- |
| A1 | Replay the CLI example in another process, change the payload under the original key, interrupt synchronous replication and try an offline submit | Same receipt byte for byte, conflict on changed data, no success on either outage |
| A2 | Crash after SQLite commit, wait two seconds, dispatch from a new process, inspect history. Run stale completion and registry tests | One classification and approval, post generation 2 succeeded. Stale overwrite tests passed |
| A3 | Repeat against a separately defined ticket-opaque@1 plan with opaque post policy, a fresh ledger and --opaque | Keyed took two calls for one update. Opaque stopped after one call and one update |
| A4 | Submitter attempted approval at 5, approver at 4 then 5. Inspect history and task identity | First two refused. Valid approval moved 5 to 6. One approval recorded. Recovery gave a provider verification instruction |
| A5 | Restart NATS, stop PostgreSQL, reconcile cold copy, exercise drain tests, run old worker on upgraded schema | Ordered live delivery resumed, incomplete backup blocked, both receipts accounted for. Drain covered by tests |
| A6 | Run guide from clean tracked source copy. Exercise in-memory, file and live NATS contracts | Recovery within 15 minutes with preinstalled prerequisites. Existing contract tests passed subject to explicit skips below |

## Timed demo and adversarial evidence

Followed the first three shell blocks in the [guide](../durable-runtime.md).
The monotonic timer included copying tracked files into a clean directory,
initdb, startup, creating the three LOGIN roles, installing the schema,
grants, definition and all commands through the ledger count. Used the copy
on PYTHONPATH and the existing virtual environment. The post-crash worker
exit check required 86. Receipt replay and final inspection followed timing.
This measures scripted execution with prerequisites installed. Human reading,
package installation and network download time remain unmeasured.

```text
{"post": 1}
(2, 1)
elapsed 6.663648458998068
{"run_id": "870b3ecf-576a-499a-a913-bfe214e913dc", "version": "1", "accepted_at": "2026-12-23T10:23:56.395087-06:00"}
replay_match
[('accepted', None, None), ('queued', None, None), ('claimed', 'classify', 1), ('completed', 'classify', 1), ('awaiting_approval', None, None), ('approve', None, None), ('claimed', 'post', 1), ('claimed', 'post', 2), ('completed', 'post', 2), ('succeeded', None, None)]
```

Opaque run and key length probes. The first key was demo-1 with changed
input. The remaining keys were zero or more copies of U+1F41D.

```text
{"error": "FORBIDDEN"}
{"error": "STALE_REVISION"}
{"claimed": false}
(1, 1)
needs_reconciliation Check provider records against task_id. Resolve only verified success. Do not retry. ['accepted', 'queued', 'claimed', 'completed', 'awaiting_approval', 'approve', 'claimed', 'recovery_stopped']
6 IDEMPOTENCY_CONFLICT
0 INVALID_KEY
1 accepted
199 accepted
200 accepted
201 INVALID_KEY
```

## Fault drills

Executed python -m tools.nats_restart_drill, tools.durable_commit_loss_drill,
tools.durable_restore_drill and tools.durable_upgrade_drill. The upgrade
command required --previous-cli and refused an initial invocation without it.
Used the trusted 3997834 executable for the rehearsal. Selected output follows.

```text
one invalid message isolated, three queued messages received in order
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
PostgreSQL 17.12 fsync=on synchronous_commit=on full_page_writes=on Unix only
offline submission refused: UNSAFE_SOCKET
restart through first result: 0.163s
negative control: receipt mismatch, keep workers stopped
restore through reinstall and reconciliation: 0.308s
last admission to reconciliation: 0.596s
2/2 receipts matched before and after reinstall, 0 missing, 0 extra
queued task completed after reconciliation, both servers stopped
MAPLE v2.3.0.dev0+g3997834
old schema refused: SCHEMA_UPGRADE_REQUIRED
stalled work detected 31.446726
stalled work detected 32.462239
old worker on upgraded authority completed, alert cleared
upgraded authority verified both receipts
rollback blocked: receipt mismatch, keep workers stopped
old schema refused: SCHEMA_UPGRADE_REQUIRED
in-place downgrade refused without changing receipts
authoritative results intact, all servers stopped
```

## Regression and verdict

`python -m pytest tests/durable tests/broker tests/test_durable_workflow.py -o addopts= -q -rs`
with MAPLE_TEST_POSTGRES=1 and private database settings. The first run lacked
a live NATS server. TestLifecycle.test_connect_is_idempotent[nats] hit
NoServersError. Interrupted remaining tests and supplied MAPLE_NATS_URL
pointing at a new disposable server for the complete run.

```text
1 failed, 260 passed, 2 skipped in 75.46s (0:01:15)
```

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
429 passed, 4 skipped in 29.48s
```

Separately ran test_broker_config_fidelity.py with sys.modules["nats"] set
to None before pytest collection to simulate the missing driver.

```text
22 passed in 0.25s
```

**QA verdict** — Local operator checks passed. No product defect reproduced.
Release sign-off remains open. This review did not independently run the
entire repository, the 24-hour soak, 100 independent faults, a fresh wheel
installation, the Temporal comparison or independent-host tests. Recheck
the integrated release build. [Security review](durable-qualification-security.md)
is separate.
