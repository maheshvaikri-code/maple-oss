# G4 review of guardrail integrations at 725fa0c

Code Reviewer · 2026-12-25 · **Pass with one minor documentation finding**

Reviewed `git diff 09c2d03..725fa0c` against the [brief](../briefs/guardrail-integrations.md), [plan](../plans/guardrail-integrations.md) and [ADR 215](../adr/215-guardrail-integrations.md).

## Findings

| Severity | Location | Finding and action | Resolution |
| --- | --- | --- | --- |
| MINOR | maple/connect/gateway.py lines 21–22 and maple/autonomy/_stage_policy.py line 20 | Connect accepts two 64-character components separated by a dot. Bound tool policies deny the resulting 129-character target even when no rule matches. Document the policy limit of 128 characters including the dot for guarded operations. | Open at reviewed commit |

## Scope and evidence

The diff keeps grants and auditing in Gateway, copies arguments and results for projection, and checks policy again after approval and credential resolution. The observer sees fixed evaluation fields. Local decisions recheck revision and time after observation. Durable handlers still pass through fenced dispatch. I inspected the two-worker integration test and durable wiring statically. Live PostgreSQL verification belongs to G5 and was outside this review.

```console
$ PATH=/tmp/maple-durable-1223/env/bin:$PATH PYTHONPATH=$PWD python -m pytest -o addopts= -q tests/autonomy/{test_guard_observe,test_local_bindings}.py tests/{connect,harness,observe}/test_guardrails.py
..........................................................               [100%]
58 passed in 0.31s
```

The excerpt omits a pytest-asyncio deprecation warning about the unset fixture loop scope. Tests cover observer failure and revocation, overlapping projection windows, charge deduplication, rejected data, approval limits and failed forks. Both Python blocks in the integration guide executed locally. A separate replay probe denied join.commit on a two-branch graph and verified no traversed edges.

```text
Simulation(status='failed', attempted=('a:done', 'b:done', 'start:a', 'start:b'), covered=(), missing=('a:done', 'b:done', 'done:__end__', 'start:a', 'start:b'), blocked=('join.commit',), approvals=0)
example passed
example passed
```

For the name boundary I used the Connect test binding, a granted lookup with approval disabled, a 64-character prefix and a suffix of 63 then 64 characters. Printing name length and call result or ConnectError code yielded

```text
128 found
129 denied
```

No blocker or major finding. Proceed to independent G5 verification.
