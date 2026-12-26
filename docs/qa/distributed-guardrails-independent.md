# Independent G5 QA for guarded distributed execution

**PASS** for the [Phase 5 brief](../briefs/distributed-guardrails.md) and ADR 214 at `131c9fe` against base `3a23e05`. QA Engineer, 2026-12-25. Testing used Python 3.12 and disposable PostgreSQL 17.12 with synthetic handlers. Security sign-off is separate.

## Acceptance checks

| Criterion | Executed checks | Result |
| --- | --- | --- |
| Separate principals, persistent approval | Guard authority reinstall, grants, separate worker processes, concurrent reviewers and workers | Pass. One consumption and one handler call. |
| Joined branches and routing | Both route outcomes, sibling failure, combined probe below | Pass. Failed branch discarded sibling writes and prevented downstream work. |
| Cross-worker revocation, stale ownership | Retirement before and during dispatch, withdrawal, late pure publication, reviewer grant loss | Pass. No stale publication. |
| Policy and authority outages | Evaluator timeout and failed authority operations | Pass. No effect on evaluation failure or publication after authority loss. |
| Ambiguous effects | Handler failure, expired claims, sweep, operator reconciliation | Pass. Terminal resolution without replay. |
| Local and static compatibility | Workflow, replay, stages, graph definition, invoice guardrails, durable workflow and static graph tests | Pass. Static compiler still rejects guarded workflows. |

## Regression evidence

Ran twice on the final candidate, including its new reviewer grant contention test. Both runs emitted a pytest-asyncio warning about the unset default fixture loop scope.

```sh
python -m pytest -p no:cacheprovider -o addopts= tests/durable/test_guard*.py tests/durable/test_graph.py tests/autonomy/test_{graph_definition,invoice_guardrails,workflow*}.py tests/test_durable_workflow.py -q
```

```text
170 passed in 2.58s
170 passed in 1.96s
```

## Independent PostgreSQL probes

At `131c9fe`, approved a paused payment and expired only the second worker's registration in PostgreSQL immediately before forwarding its dispatch call. Verified zero handler calls and zero consumption events. The query below reports state, live lease, live approval, unchanged request ID and absent intent in order. After expiring the step lease, the first worker completed once.

```text
STALE_AGENT
['leased', True, True, True, True]
completed ['run:0:pay']
```

The following supplemental probes ran at `390aac1` before the reviewer lock change. Using the test lab fixture with a fresh workspace, set amount and joined limit to 100, alternate workers through join, route and pause, then resubmit identical inputs, change amount to 101 and try a tree emoji as the run ID. Assert the original paused status remained identical. Approve with the second reviewer and race both workers. The handler recorded one execution key.

```text
ready
ready
awaiting_approval
RUN_CONFLICT
INVALID_REQUEST
['NOT_READY', 'completed'] ['run:2:pay']
```

Exercised step and approval TTLs in seconds and ASCII run ID lengths in fresh workspaces. Checked that rejected operations left the original run unchanged and no payment handler ran.

```text
lease -1 INVALID_LEASE
lease 0 INVALID_LEASE
lease 1 OK
lease 2 OK
lease 299 OK
lease 300 OK
lease 301 INVALID_LEASE
review -1 INVALID_APPROVAL
review 0 INVALID_APPROVAL
review 1 OK
review 2 OK
review 3599 OK
review 3600 OK
review 3601 INVALID_APPROVAL
id 0 INVALID_REQUEST
id 1 OK
id 2 OK
id 127 OK
id 128 OK
id 129 INVALID_REQUEST
```

No new defects or flaky failures observed. Scope was targeted regression and boundary probes. No external effects, provider integration or deployment tested.
