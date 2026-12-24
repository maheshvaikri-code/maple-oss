# Enterprise reconciliation verification · 2026-12-23

[Brief](../briefs/enterprise-reconciliation.md) ·
[ADR-178](../adr/178-enterprise-reconciliation.md) ·
[Code review](../reviews/enterprise-reconciliation.md) ·
[Independent QA](enterprise-reconciliation-independent.md) ·
[Security and privacy](enterprise-reconciliation-security.md)

Tested commit 03aad7f on macOS arm64, Python 3.12.16, PostgreSQL 17.12
and NATS 2.10.29. Local private clusters and synthetic records only.
The pytest-asyncio plugin warned about the unset fixture loop scope.

## E1–E3 · targeted checks

- A stopped copy matched the original manifest. The current policy and
  client record then flagged exactly grants and runs. Rechecking the
  original snapshot confirmed the checks left the copy unchanged.
- The audit tests covered missing intervals, altered records, reordered
  sequences, replay under another cutover, mandatory holds and readback.
  See the independent report for boundary probes.
- Live permission removal denied a write over an existing session.
  The local primary stopped before promotion. Replaying the replacement
  submission preserved the receipt count and identity. A separate TLS
  drill exercised two roles. See the [rotation exercise](enterprise-rotation.md)
  for the broker-specific active session risk.

Installed identity drill and separate PostgreSQL TLS drill output follows.

```text
active write denied and session terminated
former writer stopped and admission refused
promoted peer verified both receipts and replacement login
verified sender TLSv1.3
verified runner TLSv1.3
submitter and worker grants separated
wrong CA refused: DATABASE_UNAVAILABLE
wrong hostname refused: DATABASE_UNAVAILABLE
swapped password refused: DATABASE_UNAVAILABLE
SCRAM rejection confirmed, no logged passwords, server stopped
```

Secure NATS suite with the local broker on PATH

```text
....................                                                     [100%]
20 passed in 0.08s
```

## E4 · compatibility and packaging

Used MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1 in an isolated
database. Modules under tests/durable were test_audit, test_reconcile,
test_identity_drill, test_enterprise_recovery and test_restore_evidence.
Results below in order cover 3.12 checkout, 3.11 archive, wheel and sdist.
3.8 collected the four new modules only. Live database use requires 3.11+.

```text
22 passed in 5.82s
22 passed in 5.81s
22 passed in 5.67s
22 passed in 5.74s
21 tests collected in 0.02s
```

Verified SHA256SUMS after extraction and installed in another clean
virtual environment. Ran the [entry guide](../enterprise-reconciliation.md),
the audit example and the receipt example with synthetic acknowledgements
and a dedicated reader. Enabling row security with no read policy denied
the next check.

```text
12 passed in 5.79s
audit example passed
receipt guide passed for non-owner
filtered visibility FORBIDDEN
```

Black, isort, Flake8 on the seven new Python files, mypy on maple and
the four test modules, Bandit on the two modules and drill, pip check
and pip-audit --local --skip-editable. The drill now validates the system
temporary path before starting replication.

```text
All done! ✨ 🍰 ✨
7 files would be left unchanged.
0
Success: no issues found in 134 source files
Success: no issues found in 4 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Extended installed checks

Inserted synthetic run identities in a disposable lab and compared them
with the installed wheel as a non-owner operator. The lines show receipt
count, bytes, changed categories and elapsed seconds for a single sample.
The last probe substituted a different UUID in the final position.
These are correctness checks, without a throughput guarantee.

```text
4095 429429 () 0.012
4096 429534 () 0.011
last ID substituted ('runs',)
```

The optional existing worker partition drill imports examples.durable_ticket.
Its first invocation after the minimal quickstart failed with
`ModuleNotFoundError: No module named 'examples'`. Extract the included
examples from the verification directory for these additional drills.
They retain their private synthetic labs and stop their PostgreSQL servers.

```sh
tar xzf ../source.tar.gz examples
python -m tools.durable_partition_drill
python -m tools.durable_commit_loss_drill
python -m tools.durable_replication_drill
```

Output excluding the generated directory names

```text
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.064s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.305s
3/3 results, stale write refused after 3.090s
both servers stopped
```

## Full regression

Ran python -m pytest tests -q -o addopts= -rs --tb=short from a clean
03aad7f archive with private PostgreSQL, live loopback NATS and Harness
drills enabled. Separate runs of TestTransportFailsFast without the driver
and tests/core with Protobuf covered five environment-specific skips.
Two policy cases do not apply to the non-enforcing transports.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
3018 passed, 7 skipped, 5 subtests passed in 310.05s (0:05:10)
5 passed in 0.03s
51 passed in 0.07s
```
