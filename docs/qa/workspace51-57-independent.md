# Independent Workspace verification · Phases 51–57

**G5 QA pass for the private synthetic lab at bee59728** · 2026-12-30 · Python 3.12.16 · PostgreSQL 17.12 · unprivileged local account. Scope follows the [amended plan](../plans/workspace51-57.md) and [ADR 264](../adr/264-workspace-operations.md). Security has a [separate review](workspace51-57-security.md).

## Regression and finding

The initial focused suite at 1dda1eda reported `58 passed in 15.62s`. The [G4 collision finding](../reviews/workspace51-57.md) blocked that build. The new test submits a failed durable incident without history, collides with a legitimate reservation and checks that closure is refused without a receipt or lost reservation. I ran it on the corrected code and observed `1 passed in 5.75s`.

The wider suite initially reported `245 passed, 6 skipped in 34.41s` because the storage tests require explicit opt-in. I ran the full set again with the fix and new regression, passing the environment from tests.workspace_runtime_lab.cluster and MAPLE_TEST_POSTGRES=1 to pytest. The three changed file hashes at invocation matched the committed blobs in bee59728. Pytest warned about the unset asyncio fixture loop scope.

```text
$ python -m pytest -p no:cacheprovider -o addopts= -q -rs tests/test_workspace_*.py tests/test_enterprise_installation.py tests/test_connect_installation.py
252 passed in 41.86s
```

## Independent exercises

**51 and 55 · operator guide.** Started tests.workspace_operations_lab --failed-router. Used private stdin pipes for the operator CLI. Empty, Unicode and malformed incident IDs failed. Revisions one below and above the actual value, zero, negative and a 101-digit integer failed. Red author and blue operator attempts failed. Inspection remained unchanged. One correct close succeeded and replay failed. Events stayed identical, blue stayed empty and the output contained neither key, question fragment, submission, thread nor actor. Selected probe output shows tenant, command and exit status.

```text
red list 0
red inspect 0
['failed', 'not_started', 'not_started']
blue close 1 Operation unconfirmed. Check the lab, authority and incident.
red inspect 0
red close 0
red close 1 Operation unconfirmed. Check the lab, authority and incident.
red inspect 0
blue list 0
shutdown 0
```

In a separate disposable cluster I changed the pending actor, checked refusal and retention, restored the actor and closed the failed request. I then interrupted a different submission before workers started. The queued request remained pending after closure was refused. Starting workers and resuming the same submission completed it.

```text
mismatched actor denied True
queued denied True
resumed succeeded
```

The automated operations tests also exercised Mermaid output, cross-gateway 409 responses, immutable audit, active leases and two competing closures of an uncertain evaluator. The stub recorded one invocation across the incident and replay attempt.

**52–53 · local processes.** Separate workspace_routes invocations using one temporary directory matched a return question, recalled it, then withheld recall across tenant and thread changes. Fresh lookup cleared the scope. Threads of length 1, 63 and 64 succeeded. Empty and 65 failed. Unicode questions of 1, 499 and 500 characters succeeded. Empty and 501 failed. Selected output shows tenant, question length, thread length, exit status and reason, followed by snapshot permissions.

```text
red 15 4 0 matched
red 9 4 0 recalled
blue 9 4 0 no-context
red 9 5 0 no-context
red 9 4 0 no-context
red 7 4 0 unsupported
red 15 4 0 ambiguous
0o600
```

**54 · offline fixture.** Extracted variant, evidence matches, quality basis points, simulated calls and cost from python -m tools.workspace_quality. Unknown cost remained null in JSON.

```text
adverse 5 0 4 None
concise 5 10000 4 None
handbook 5 10000 0 None
```

**56–57 · scaling and installation.** Automated tests covered invalid counts, one and three replicas, failed startup cleanup, shutdown, restricted job inputs and trial rejection of bad replay, tenant, draft and count. Actual matched trial on bee59728 follows.

```text
$ python -m tests.workspace_scale_trial
{"scope": "synthetic-loopback", "rounds": 10, "results": [{"replicas": 1, "completed": 20, "failures": 0, "p50Ms": 271.72, "p95Ms": 395.8, "p99Ms": 396.51}, {"replicas": 2, "completed": 20, "failures": 0, "p50Ms": 382.59, "p95Ms": 402.57, "p99Ms": 404.02}]}
```

Two replicas had higher median latency here. These small local samples establish no speedup. No remote host, live model, production installation, deployment or soak was exercised. Local routing and recall do not verify live gateway integration.
