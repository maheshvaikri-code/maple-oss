# Workspace operations qualification · 30 December 2026

Local macOS account, temporary PostgreSQL 17 clusters, synthetic tenants and offline fixtures. Base 24e6deba. The [scope amendment](../plans/workspace51-57.md) restricts routing, recall, evaluation and workflow inspection to local tools and reports. The [audit](../capability-audit-51-57.md) accounts for all top-level Python packages and application folders. Source and historical evidence were inspected directly because Graphify was unavailable.

## What changed and how it was checked

| Phase | Observed result | Boundary |
|---|---|---|
| 51 | Both gateways refused a closed ID and accepted unrelated work. Simultaneous closure had one winner. The simulated uncertain call was issued once. | Closure releases Workspace admission only. It cannot settle an unknown external outcome. |
| 52 | The routing CLI selected the returns policy and rejected ambiguous or unsupported requests. | Three fixed handbook topics. No autonomous external selection. |
| 53 | A separate invocation recalled a topic. Changing tenant or requesting fresh input produced no context. | Owner-only local files. Tenant and thread are scopes, not proof of identity. |
| 54 | Four deliberately wrong rewrites failed despite correct evidence. The handbook and concise fixtures passed four scored cases each. All three abstained on the fifth. | Small lexical rubric. No live model, billing, or semantic correctness guarantee. |
| 55 | Inspected failed, successful and uncertain runs. Mermaid showed the failed router at attempt three and two unstarted stages. | Read-only graph export, no changes to Designer or Studio controls. |
| 56 | One to three replicas per stage, readiness checks, failed-start cleanup, rollback and loopback refusal were exercised. | Installation manifests checked locally. No actual Kubernetes or Docker runtime on this host. |
| 57 | Cross-gateway state, replay, exact citations and Studio counts matched for both replica counts. | Local paired requests only. No sustained throughput, production SLA or competitive ranking. |

## Review corrections

The first operator checks exposed a translation of permission refusal to a generic database error. An internal exception now keeps permission refusal separate from I/O. The [code reviewer](../reviews/workspace51-57.md) then demonstrated a conflicting durable submission without history. Reproduction before the fix and the operator suite after bee59728 reported

```text
E   Failed: DID NOT RAISE Conflict
1 failed, 3 deselected in 5.00s
4 passed in 13.11s
```

The closure now rebuilds the admission payload using the locked thread history. A mismatch leaves the reservation and original record intact. An additional disposable exercise used an accepted first turn, a simulated malformed follow-up, closure and a freshly opened Enterprise instance. The independent CLI drill separately exercised gateway processes.

```text
Committed parent unchanged after uncertain follow-up. Reopened gateway found receipt and denied replay. Two simulated calls for two turns.
```

See [independent QA](workspace51-57-independent.md), the [code recheck](../reviews/workspace51-57-recheck.md) and the [security recheck](workspace51-57-security-recheck.md) for verification details. The rechecks supersede the initial reviews. Current dependency advisory coverage remains unverified.

## Scale observations

The three [engineering comparisons](workspace-scale.md) exercised 120 primary requests. Independent QA ran 40 more. A separate invocation on the corrected application code, overlapping regression tests, returned

```json
{"scope": "synthetic-loopback", "rounds": 10, "results": [{"replicas": 1, "completed": 20, "failures": 0, "p50Ms": 375.3, "p95Ms": 394.91, "p99Ms": 406.41}, {"replicas": 2, "completed": 20, "failures": 0, "p50Ms": 262.6, "p95Ms": 336.98, "p99Ms": 399.53}]}
```

All 200 primary requests across these five trials passed. Each was also read back and replayed on the peer. Median latency changed direction between trials. The sample is too small to recommend a replica count on performance grounds.

## Integrated checks

At 1d2518a4 the focused run used disposable PostgreSQL and NATS with tests/test_workspace*.py, installation, workflow gates and Management Studio. Black, isort, Flake8, mypy and Bandit covered changed Python files. The asyncio plugin reported the existing unset fixture loop scope warning. The final test-only commit checks non-POSIX refusal without touching files, simulated on this Mac. Native Windows was not exercised.

```text
268 passed in 41.58s
15 files would be left unchanged.
0
Success: no issues found in 15 source files
```

Chrome smoke checks on the corrected gateway used the existing Playwright scripts. No browser code changed.

```text
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
```

## Full local regression and disposition

Ran `python -m pytest -o addopts= -q -rs` with disposable socket-only PostgreSQL, local NATS and the Harness drill enabled. The first run began before operator tests were collected. The second run started at bee59728 with the corrected application and all four operator tests. The only subsequent test change was 1d2518a4, independently covered by the 268-test run and 21-test rechecks. Do not add overlapping counts.

```text
7174 passed, 7 skipped, 5 subtests passed in 416.17s (0:06:56)
7178 passed, 7 skipped, 5 subtests passed in 432.46s (0:07:12)
waiting for server to shut down.... done
server stopped
```

Four broker cases depended on driver availability or transport policy. Three serialization cases required unavailable protobuf. There were no application changes after the second run began. The [scope review](../reviews/workspace51-57-scope.md) approved the private synthetic preview. The [brief amendment](../briefs/workspace51-57.md#accepted-scope-amendment) records the CLI-only recall boundary. No hosted CI, publication, production deployment, live inference, multi-host exercise or 24-hour soak was performed in Phases 51–57.
