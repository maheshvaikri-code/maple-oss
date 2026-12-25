# MAPLE Observe QA · 24 December 2026

[ROLE: QA Engineer] · Class L · G5 · macOS, Python 3.12.16

Reviewed the operator contract in `eb32522..a861475`. Initial execution used `b518092db852c172ad8ede08f4ccfff5b6ae76ce`, which adds only the test package marker. Tests used the shared test environment. The installed CLI ran in separate processes inside a disposable owner-only directory. All inputs were synthetic.

## Acceptance checks

| Brief | Execution | Observation |
|---|---|---|
| 1 | Contract, adapter and CLI tests, including Bot hit/miss and an agent with a scripted provider | The tests verified that request and response text stayed out of observations. The CLI trace joined four kinds. |
| 2 | Recomputed model cost from the demo card | (39,000 − 600) × 1,000 + 600 × 100 + 11,700 × 3,000 = 73,560,000 nanoUSD. The 240 reasoning tokens are included in completion at the same rate. The model subtotals reconcile. |
| 3 | Adapter scoring tests and installed check command | Error, latency and cost gates fired. Missing score and cost each raised an alert on an empty sample. |
| 4 | Signed CLI exchange, repeat import and 16 simultaneous SDK clients writing four distinct identities to a new ledger | The second import added zero. Four unique rows survived. The wrong tenant returned exit 2. Conflict and rollback tests passed. |
| 5 | Compared eval windows [1000, 2000) and [2000, 3000) with six observations each | A drop of 1,300 basis points triggered the gate only at the stricter limit. |
| 6 | Parsed JSON, checked HTML title and absence of script tags, inspected Prometheus series | 21 unlabeled lines without the tenant identifier. No visual or assistive technology qualification. |
| 7 | Exercised permissions, retention, restore and malformed files | Backup model JSON matched the original. A pre-cutoff import failed after pruning. See QA-1 for zero-length storage. |

## Targeted regression

`python -m pytest -q tests/observe` with pytest 9.2.0. pytest-asyncio warned about the unset fixture loop scope. The repository-wide suite and security verdict are separate checks.

```text
collected 102 items
============================= 102 passed in 8.76s ==============================
```

## Operator evidence

Selected output from a subprocess harness invoking `.venv/bin/maple-observe --db … --tenant demo`. Check rows show arguments, process exit, parsed alerts, count, current score and baseline score. Other JSON rows show parsed fields. The key was ephemeral.

```text
demo 0 {'added': 48}
{'cost_nusd': 73560000, 'prompt_tokens': 39000, 'completion_tokens': 11700, 'cached_tokens': 600, 'reasoning_tokens': 240, 'p95_ms': 360}
{'atlas': 39630000, 'cedar': 33930000}
trace demo-1 0 ['eval', 'model', 'tool', 'workflow']
check --kind eval --start-ms 2000 --end-ms 3000 --baseline --min-count 6 --max-quality-drop-bp 1299 1 ['quality_drop'] 6 8500 9800
check --kind eval --start-ms 2000 --end-ms 3000 --baseline --min-count 6 --max-quality-drop-bp 1300 0 [] 6 8500 9800
check --kind eval --start-ms 2000 --end-ms 3000 --baseline --min-count 6 --max-quality-drop-bp 1301 0 [] 6 8500 9800
check --kind agent --min-count 1 --max-cost-nusd 1 --min-quality-bp 1 1 ['quality_missing', 'cost_missing', 'sample_low'] 0 None None
check --kind tool --max-error-bp 833 1 ['error_high'] 12 None None
check --kind model --max-p95-ms 359 --max-cost-nusd 73559999 1 ['latency_high', 'budget_exceeded'] 12 None None
check --kind model --max-p95-ms 360 --max-cost-nusd 73560000 0 [] 12 None None
export batch --producer example --key-file k 0 {'exported': 48}
ingest batch --producer example --key-file k 0 {'added': 48}
ingest batch --producer example --key-file k 0 {'added': 0}
backup snap 0 0
prune --before-ms 2000 0 {'count': 24, 'confirmed': False, 'floor_ms': 0}
prune --before-ms 2000 --confirm 0 {'count': 24, 'confirmed': True, 'floor_ms': 2000}
ingest batch --producer example --key-file k 2 0 maple-observe: ingest failed. Check input, tenant, window and private file permissions.
report 0 [] 24 8500 None
```

## Concurrency and boundaries

The SDK harness synchronized 16 workers on a barrier, varied agent cardinality and batch size together, then varied the window size independently.

```text
first-open inserts 4
first-open rows 4
groups 999 999
batch 999 999
groups 1000 1000
batch 1000 1000
groups 1001 Observe dimension exceeds 1000 groups
batch 1001 ledger batch too large
rows 99999 99999
rows 100000 100000
rows 100001 Observe window exceeds 100000 events
```

A separate physical capacity drill wrote 100 batches of 1,000 unique agent records, attempted one additional identity, replayed the final identity, backed up and reopened the snapshot.

```text
persisted 100000
overflow ledger capacity exceeded
replay 0
restored 100000
```

## QA-1 · High · Truncated storage accepted as a new ledger

In an owner-only temporary directory create a zero-byte mode 0600 file named `empty`, then run `maple-observe --db empty --tenant demo report`. The command should reject the invalid ledger with exit 2 and preserve the file. On b518092 it silently created a new ledger, masking the loss of previous tenant binding and retention state. The harness printed the parsed report and resulting file size.

```text
report 0 [] 0 None None
empty size 20480
```

**Initial QA verdict** · Returned to G3 for QA-1.

## Reverification · 0b05a9d0b6d65c89b5b81506d520d7f7cd5a63f5

**QA verdict · Pass for the local Observe scope.** QA-1 was fixed in 93e6b95 with regression test `test_empty_restore_never_reinitializes`. The original CLI reproduction now exits 2 and preserves the zero-byte file. A new 16-client first-open drill still produced four unique inserts. Repeated the operator harness above on the corrected build. The empty-sample gate now also identifies the missing scored and model samples.

The evidence-count fix in 0b05a9d includes `test_gate_counts_evidence_not_just_rows` for partial scoring and timing across two windows. An independent budget check on the full demo with a 99,999,999 nanoUSD ceiling confirmed that 48 total observations cannot satisfy a minimum of 13 model calls.

```text
report 2 0 maple-observe: report failed. Check input, tenant, window and private file permissions.
empty size 0
first-open inserts 4
first-open rows 4
minimum 11 rows 48 calls 12 exit 0 []
minimum 12 rows 48 calls 12 exit 0 []
minimum 13 rows 48 calls 12 exit 1 ['model_sample_low']
check --kind agent --min-count 1 --max-cost-nusd 1 --min-quality-bp 1 1 ['quality_missing', 'cost_missing', 'sample_low', 'scored_sample_low', 'model_sample_low'] 0 None None
```

Final targeted run with `python -m pytest -q --no-cov tests/observe`

```text
collected 104 items
============================= 104 passed in 5.77s ==============================
```
