# Phase 1 local verification · 2026-12-26

Base 655a67f. Implementation through b961c1b. The subsequent README clarification and evidence records change documentation only. Follow the [operator guide](../engineering-gates.md) and [independent QA record](engineering-gates-independent.md).

## Failure history

The first full run at 98dc3c5 exposed a workflow contract mismatch. The new step displaced two existing inline checks and changed the XML location. The independent reviewer also reproduced contradictory summary attributes. The correction restored both original checks, retained the original filename, rejected existing reports before running pytest and restricted accepted XML to the expected pytest shape. No existing tests were removed or relaxed.

```text
7 failed, 5047 passed, 7 skipped, 5 subtests passed in 331.19s (0:05:31)
```

## Final local results

Clean archive of b961c1b on macOS with Python 3.12, temporary socket-only PostgreSQL 17, local NATS and Harness drill enabled. Ran python -m pytest -q -o addopts= -rs --tb=short. Two skips require an absent NATS driver, two cover brokers without policy enforcement and three need optional Protobuf. The pytest-asyncio fixture scope warning remains.

```text
5061 passed, 7 skipped, 5 subtests passed in 345.87s (0:05:45)
waiting for server to shut down.... done
server stopped
```

Focused workflow and fixture tests, followed by the final three durable workflow steps executed from YAML in another clean archive. The separate upgrade drill used the Git worktree for its pinned baseline. Output excerpts follow. Counts overlap the full run.

```text
52 passed in 1.79s
durable: 835 distinct passing tests
tests=835 skipped=0
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
```

Installed Core and Bot from local source with cached build wheels and existing test dependencies. Ran bash tools/check_applications.sh with offline npm, Node 24 and Chrome. Tested the application script locally without recreating the hosted Ubuntu image.

```text
95 passed in 1.93s
applications: 95 distinct passing tests
Returns policy: You can return unused items within 30 days.
ℹ pass 105
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
Designer browser walk passed
```

The local invoice example ran to completion with one simulated receipt. The focused agent approval, input, notification and language checks ran after the README clarification. Verified formatting, import order, flake8 and mypy on Core and the four changed Python files. Bandit ran on Core. Output excerpts follow.

```text
completed [10000]
34 passed in 4.22s
README has all 5 required sections
All 219 files have proper license headers
Success: no issues found in 219 source files
Success: no issues found in 4 source files
```

The ten translated guides share tested command blocks. Native linguistic review and Windows PowerShell execution remain open. Hosted workflows, live advisory refresh, remote branch rules, release and deployment were outside the local run.
