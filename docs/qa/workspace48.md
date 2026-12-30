# Phase 48 · local qualification

2026-12-29 · branch feat/workspace-team · base 57869def · code through 563e026a

## Live model

A private PostgreSQL lab and loopback Qwen service handled two synthetic returns questions. The follow-up was “How long?”. Replaying it left two events. Rates of 100 and 300 nanoUSD per token were test inputs. The earlier 8B response exposed a reasoning-prefix parsing issue. The final live run used the available 1.7B model explicitly. The 8B path has scripted coverage only after the fix.

```text
Local Qwen 1 Returns policy · Local Qwen (qwen3-1.7b) 30-day answer verified
Local Qwen 2 Returns policy · Local Qwen (qwen3-1.7b) 30-day answer verified
{'count': 2, 'p95Ms': 572, 'promptTokens': 238, 'completionTokens': 70, 'costNusd': 44800}
```

A separate [Chrome run](workspace48.png) measured 603 ms p95, then exercised submission and approval. The screenshot shows synthetic event metadata. The AG-UI client 1.0.9 check ran separately across the two gateways.

```text
studio both themes 1440/1280/360/640 checked
author both themes 1440/1280/360/640 checked
Live Chrome Qwen context, human approval, Studio trace and redaction passed
Gateway 1 RUN_FINISHED Returns policy 1
Gateway 2 RUN_FINISHED Returns policy 2
```

## Regression

The broad Python run with disposable PostgreSQL and NATS started before the final principal validation and model changes. Two skips covered an unavailable missing-driver condition, two concerned transport policy support and three required protobuf. The second line is the subsequent focused run of tests/test_workspace*.py and tests/test_management_studio.py on the updated code. The last three lines are the team, Workspace and Management Studio Playwright lanes respectively.

```text
7081 passed, 7 skipped, 5 subtests passed in 387.57s (0:06:27)
158 passed in 4.10s
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```

See [code review](../reviews/workspace48.md), [independent QA](workspace48-independent.md) and [security](workspace48-security.md). This qualifies the private lab only. No production data or external deployment.

## Final local checks

The documented quickstart was launched with an immediate newline on stdin, comparing the two URLs and all keys in memory. The header, README and secret checks ran at 7207d351. Black, isort, flake8, mypy and Bandit completed successfully for the changed Python files.

```text
Quickstart passed: 2 gateways, 16 distinct keys, clean exit.
All 239 files have proper license headers
README has all 5 required sections
Secret scan clean across 9 commit(s).
10 files would be left unchanged.
0
Success: no issues found in 10 source files
```
