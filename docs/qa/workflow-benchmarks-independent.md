# Phase 43 · Independent G5 QA

28 December 2026 · QA Engineer · `0c6bb307..91a109c5bcebe08f593ddc25049ca4c319312f80` · Python 3.12.16

**Decision — PASS for focused verification.** No blocking, major or minor defects found. Full regression, hosted execution and security sign-off remain separate checks. Neither measurement grants release authority.

## Acceptance checks

1. Ran `python -m tools._invoice_matrix` locally. Independently checked both its JSON and the [saved samples](workflow-benchmarks-invoices.json) for the exact rotating 18-width sequence, 100 warmups and 1,000 measurements each, ordered latency percentiles bounded by elapsed time, throughput from elapsed time, six samples per width, all medians, maximum RSS and a false release flag. Output columns are source, threads, workflows/s, p50/p95/p99 µs, CPU ms and peak MiB.

~~~text
saved 2 26929.345422247774 36.3125 39.7915 57.6455 37.795 42.171875
saved 4 26861.868301849874 36.458 39.021 57.0205 38.042 41.796875
saved 8 26685.95652414992 36.6045 39.979 50.854 38.543 41.6875
live 2 26111.893507308232 36.5625 42.521 70.333 38.751 41.890625
live 4 26435.694103646696 36.479 41.0625 63.9165 38.5925 42.0625
live 8 26058.044097690865 36.5005 46.125 65.9165 39.463 41.8125
~~~

2. Recomputed both engines' medians from the [four saved pairs](workflow-benchmarks-recovery.json), checked alternating order, positive durations and the false release flag. The service-free tests exercised invalid outcomes, isolation, native stdout suppression, descriptor restoration and last-trial failure. Approval and same-key audits depend on the original comparator and [recorded ledger checks](workflow-benchmarks.md). I did not start services or access private ledgers. The recorded Temporal queue errors remain unexplained.

~~~text
maple {'setup_s': 0.506, 'recovery_s': 1.0375}
temporal {'setup_s': 0.106, 'recovery_s': 2.0134999999999996}
~~~

3. The durable workflow diff adds only the matrix after the existing load command. Focused tests cover required placement, 60-second child timeout, invalid reports and withholding partial output. Independently exercised the invoice parser at one below, at and one above 4,096 bytes, 1,000 runs, 100 warmups, width 2 and the signed 64-bit maxima for CPU and RSS.

~~~text
18 boundary checks passed
~~~

## Local regression

~~~sh
python -m pytest -o addopts= -q tests/{test_invoice_matrix,test_paired_recovery,test_durable_workflow}.py
python -m pytest -o addopts= -q tests/{test_invoice_matrix,test_paired_recovery,test_durable_workflow,test_enterprise_load}.py
~~~

~~~text
57 passed in 0.22s
84 passed in 0.26s
~~~

Both runs emitted the pytest-asyncio deprecation warning for unset `asyncio_default_fixture_loop_scope`. No test failures or retries.

## Integration correction · 7278ae6e..acc444d7

**Findings — none.** Adding `tests/test_recovery_gateway.py` to the four-file regression command above produced `90 passed in 0.58s`. Controlled time tests verified acquisition, continued contention and revocation after a delayed Busy response, preserving the original owner, token and five-second lease. An independent contention probe at 5.999, 6 and 6.001 seconds produced exactly two attempts each. Only the first case slept before the final attempt.

**Decision — PASS for focused G5 verification.** The disposable database handoff and full suite require separate evidence. No services were started in this review.
