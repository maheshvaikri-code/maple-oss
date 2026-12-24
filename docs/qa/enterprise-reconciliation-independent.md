# Independent G5 verification of enterprise reconciliation

QA Engineer · 2026-12-23 · Source candidate `03aad7fd81160186e06269541294de2c6f54256a`
against `f3ec227`. Excluded the unrelated README edit. Python 3.12.16,
PostgreSQL 17.12, private Unix sockets and loopback NATS on port 24823.

## Acceptance checks

| [Criterion](../briefs/enterprise-reconciliation.md) | Executed check | Result |
| --- | --- | --- |
| E1 | Live cutover and restored cold copy, malformed and duplicate inputs, forbidden reader | Passed. The old manifest still matched while independent checks found missing grants and runs. A JSON null reply counted as answered. |
| E2 | Audit documentation example, gap and rollback checks, held and expired batches, tampered archive readback | Passed. The original source bytes survived the copy and corruption test. |
| E3 | Live SCRAM drill, refusal of ambiguous login failure, unsafe path and surviving PID file | Passed. See milestones below. Separate-host procedure reviewed only. |
| E4 | Source regression subset and changed paths under maple, tools and tests | Passed locally for this subset. Only new Python files in these trees. Installed kit and full regression require separate evidence. |

## Live regression

I enabled `MAPLE_TEST_POSTGRES=1` and `MAPLE_TEST_HARNESS_DRILL=1` against
a new isolated database on each run. Both runs emitted a pytest-asyncio
deprecation warning for the unset default fixture loop scope. Output excerpts follow.

```console
$ python -m pytest tests/durable/test_reconcile.py tests/durable/test_audit.py tests/durable/test_identity_drill.py tests/durable/test_restore_evidence.py tests/durable/test_enterprise_recovery.py -q -o addopts= -rs --tb=short
......................                                                   [100%]
22 passed in 6.03s
```

```console
$ python -m tools.durable_identity_drill
active write denied and session terminated
former writer stopped and admission refused
promoted peer verified both receipts and replacement login
```

Second run of the same five test files on a fresh cluster

```text
......................                                                   [100%]
22 passed in 5.61s
```

## Additional boundary checks

I pinned the receipt example after padding with spaces, changing the run key
to repeated 雪 characters or substituting distinct operator principals.
I sealed and verified consecutive events and single-event batches. Each row
gives the maximum, then results one below, at and one above that maximum.

```text
audit example OK
bytes 1048576 ok ok UNTRUSTED_EVIDENCE
run key 200 ok ok INVALID_EVIDENCE
grant count 4096 ok ok INVALID_EVIDENCE
events 4096 ok ok INVALID_AUDIT
batches 128 ok ok INVALID_AUDIT
sequence 9223372036854775807 ok ok INVALID_AUDIT
cutover 100 ok ok INVALID_AUDIT
```

**QA verdict** — Independent source checks passed on the first attempt
and repeated cleanly. No defects found or human interventions required.
Security review, installed artifact verification and full regression remain
separate gate inputs. Local execution establishes no independent failure domain.
