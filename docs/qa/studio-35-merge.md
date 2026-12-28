# PR 35 · Independent Merge Council QA

**PASS for the Studio source merge to main** · QA Engineer · 27 December 2026

Reviewed `00bf9f0..d0a47735deb54738d44a1d2ea092151de11f1346`. No outstanding QA blockers found. Security and release decisions belong to their respective reviewers.

## Regression evidence

I ran the complete Studio Python selection once in the original checkout with disposable PostgreSQL enabled. Pytest emitted a deprecation warning about the unset asyncio fixture loop scope. No failures, skips or retries.

```text
$ PATH=/tmp/maple-durable-1223/env/bin:/tmp/maple-durable-1223/pg/bin:$PATH PYTHONPATH=$PWD MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q tests/test_*studio*.py
530 passed in 32.07s
```

The range passed `git diff --check`. The working copy of tools, tests and apps matched d0a4773. Local README.md edits and untracked assets/ were outside the candidate and this verdict.

## Acceptance checks

I compared the five phase briefs with their review records and the executed regression selection. The linked reports supply the prior browser evidence.

| Phase | Evidence checked |
| --- | --- |
| [Capabilities](studio-capabilities-independent.md) | Workspace search, session isolation and keyboard selection after refresh and removal. |
| [Workbench](studio-workbench-independent.md) | Scoped history, stale approvals, replay refusal, uncertain effects and offline graph validation. The review records the fix for queue and session loss after a wrong secondary key. |
| [27](studio-27-independent.md) | Comparison window edges, missing versus zero observations, installed operation redaction, campaign receipts and visual editing. |
| [28](studio-28-independent.md) | Workspace denial before telemetry reads, connector contention, extension filtering, proposal limits and focus at double zoom. |
| [29](studio-29-independent.md) | Read-only scoped incidents, incomplete trend coverage, release pins, tampered and mismatched graphs, competing decisions and consumed approval after failure. |

The [integrated phase 29 report](studio-29.md) records nine Chrome profiles and the full repository regression with seven documented skips. I verified that every change from its tested revision 1d9276a through d0a4773 was under docs/. I did not rerun Chrome or the repository-wide suite. This vote covers local source integration only. Hosted checks, deployment and promotion remain separate.
