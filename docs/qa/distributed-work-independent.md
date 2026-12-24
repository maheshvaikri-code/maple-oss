# Independent QA for distributed execution and capacity

**G5 QA verdict — pass for the three private previews at `e40f6ea`.**
2026-12-24 · macOS · Python 3.12.16 · PostgreSQL 17.12 · private Unix socket,
TCP disabled, synthetic work only. The cluster was stopped after verification.
Security review and release qualification are separate.

## Regression evidence

With `MAPLE_TEST_POSTGRES=1` and the private database configured through
`MAPLE_PG_*`, the focused run exercised all new unit and integration cases.

```text
$ python -m pytest -o addopts= -q tests/durable/{test_graph,test_distributed_evaluation,test_exchange_quota}.py
38 passed in 0.54s
$ python -m pytest -o addopts= -q tests/durable
406 passed, 7 skipped in 18.39s
```

The seven additional cluster drills require `MAPLE_TEST_HARNESS_DRILL=1`.
They were outside this run. Pytest also warned about the unset default
async fixture loop scope.

## Acceptance and edge checks

| Area | Focused coverage | Independent execution |
|---|---|---|
| Workflow | Unsupported graphs, lost-claim recovery under a second login, stale lease rejection and request replay | Ran a 3-step graph with consecutive 16-branch and 2-branch groups. Both joins preserved declared order and the Unicode input survived. |
| Evaluation | Interrupted submission, conflicting manifest, parallel workers, unavailable and malformed outcomes, ledger restart and conflicts | Scheduled 256 distinct 128-character case IDs under a 128-character campaign. Alternated pass flags, collected all outcomes and replayed against a reopened ledger. |
| Mail | Grant checks, concurrent duplicate and distinct keys, tenant separation, capacity changes and inventory | Installed the exchange SQL from `eff0eb6` in a second database. Submitted mail, upgraded, capped at one and recovered the original ID. JSON null released the slot. In another workspace, configured the maximum integer cap then lowered it to five. Synchronized 18 sends between three logins in a ring and cleared every admitted request. |

Selected output from the independent Python probes follows.

```text
pre-upgrade request replayed, new rejected MAILBOX_FULL
post-upgrade retry accepted
{'end': [['x15', 'x14', 'x13', 'x12', 'x11', 'x10', 'x9', 'x8', 'x7', 'x6', 'x5', 'x4', 'x3', 'x2', 'x1', 'x0'], '雪']}
pending 5 MAILBOX_FULL 13
remaining 0
scheduled 256
collected 256 reopened 0 {'total': 256, 'passed': 128, 'failed': 128}
```

## Defect verification

On `a19396c`, the new regression test pinned branches left then right and
constructed a worker with the reverse order under the same version. The
worker accepted the stale plan and could change the meaning of an ordered join.

```text
E       Failed: DID NOT RAISE DurableError
FAILED tests/durable/test_graph.py::test_stale_worker_topology_refused_before_claim
1 failed, 37 passed in 0.52s
```

The focused and durable runs above include the fix in `e40f6ea`. The
regression now confirms rejection before worker registration. No unresolved
failures remained in the executed checks.
