# MAPLE Observe G4 review · eb32522..0b05a9d

Code Reviewer · 24 December 2026 · [Brief](../briefs/maple-observe.md) · [Plan](../plans/maple-observe.md) · [Decision](../adr/190-observe.md)

**G4 pass at 0b05a9d.** The initial review returned a861475 to build. All three findings are resolved.

| Severity | Location | Finding | Resolution |
|---|---|---|---|
| MAJOR | maple/observe/ledger.py lines 77–84 and 115–117 | Opening an existing zero-byte file initializes a new tenant ledger. A truncated snapshot appears healthy and empty, with no retention floor or prior identities. | Fixed at 0b05a9d. Exclusive creation and a bounded directory lock coordinate startup. Existing empty files are rejected unchanged. |
| MAJOR | maple/observe/__main__.py lines 201–208 | The minimum sample check counts every row, even when just one contributes to the requested score and latency gates. A sparse baseline also satisfies the minimum. | Fixed at 0b05a9d. The CLI checks scored, timed and model counts for enabled metrics, plus baseline scores for quality drops. |
| MINOR | docs/observe.md, Exchange between hosts | Splitting by timestamp cannot separate more than 1,000 records per producer at one millisecond. | Resolved at 0b05a9d. The guide documents SDK slicing from one fixed snapshot. |

## Initial evidence at a861475

Ran `python -m pytest -q tests/observe` on the reviewed checkout. Last line follows.

```text
============================= 102 passed in 10.28s =============================
```

Independent local probes used disposable private directories and synthetic IDs.

1. Created a zero-byte mode 0600 file and ran `report`. Printed size before, size after, exit code and JSON count.

```text
0 20480 0 0
```

2. Recorded ten eval events. Only the first carried a 10,000 bp score and 1 ms duration. Ran `check --kind eval --min-count 10 --min-quality-bp 10000 --max-p95-ms 1`. Printed exit code and selected JSON fields.

```text
0 {'count': 10, 'timed': 1, 'scored': 1, 'alerts': []}
```

3. Appended two batches of 1,000 and one event at timestamp 10 from producer p. Ran `export` for p with `--start-ms 10 --end-ms 11`. Printed row count, exit code and stderr.

```text
1001 2 maple-observe: export failed. Check input, tenant, window and private file permissions.
```

## Scope

Reviewed the event contract, subset pricing, Core projections, Bot opt-in, transactional replay and pruning, backup, signed exchange, reporting, rendering, CLI, packaging, tests and operator guidance. Changes fit the local development preview. The probes above cover cases outside the passing tests. Full-suite results, security sign-off and site qualification are separate.

## Re-review at 0b05a9d

Reran the three probes above. The empty file remained empty, with exit 2 and no stdout. The sparse check exited 1 with both missing-sample alerts. The single-file export still correctly rejected 1,001 events. The documented SDK approach imported two signed slices and reproduced the source rows exactly.

```text
0 0 2 ''
1 {'count': 10, 'timed': 1, 'scored': 1, 'alerts': ['scored_sample_low', 'timed_sample_low']}
1001 2 [1000, 1] True
```

Ran `python -m pytest --no-cov -q tests/observe/test_{ledger,cli}.py`, including concurrent first opens, empty restore and sparse baseline regressions. Pytest also warned that the asyncio fixture loop scope is unset.

```text
tests/observe/test_ledger.py ............                                [ 70%]
tests/observe/test_cli.py .....                                          [100%]

============================== 17 passed in 6.47s ==============================
```
