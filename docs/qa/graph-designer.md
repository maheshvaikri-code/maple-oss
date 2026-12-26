# Graph Designer qualification · Phase 7

Private feature branch `feat/guardrails-graph`, base `37e5087`. No public services, production systems or live connectors were used. The [brief](../briefs/graph-designer.md), [architecture](../adr/216-graph-designer.md) and [implementation plan](../plans/graph-designer.md) define the boundaries.

## Work history

| Commit | Work and observed outcome |
|---|---|
| dfbc1d0 | Defined immutable version and role contracts. |
| 709085a | Implemented the server and CLI. The initial static allowlist test failed while the files were absent. |
| 0dc85e2 | Added typed validation, append-only history, stale-save checks and synthetic simulation. |
| 75d0fe6 | Added layout, pan, zoom and keyboard and pointer movement. |
| ab3490a | Integrated the editor, version comparison, run inspector and package assets. The server suite passed. Started full Python regression. |
| d4df108 | Fixed empty auditor controls. Expanded Chrome coverage to include touch, draft preservation, pointer edits, diff, stale save, invalid import and auditor write refusal. |
| b738368 | Preserved missing guard keys during editing and grouped route labels that share a destination. Rechecked both reproductions. |
| 7a13d10 | Added the guide, diagrams, screenshot, README and changelog. |

Read the independent [code review](../reviews/graph-designer-code.md), [security review](../reviews/graph-designer-security.md) and [QA report](graph-designer-independent.md). The [screenshot](graph-designer.png) shows the installed example without credentials.

## Final implementation checks

macOS arm64, Python 3.12.16, Node v24.24.0. Reuse the MAPLE Web locked Playwright dependency and local Chrome. The browser test starts a disposable server and blocks requests to any other origin. Output excerpts for b738368 follow.

```text
$ python -m pytest -o addopts= -q tests/designer
32 passed in 0.13s
$ node --test tests/designer/canvas.test.mjs
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
$ node tests/designer/browser.mjs
Designer browser walk passed
```

The Chrome walk verified the editor and auditor with separate contexts. The test checks the accessibility tree, keyboard input, pointer movement and a 390 px touch viewport. Touch is emulated. Physical device and manual screen reader testing remain unverified.

The isolated build used a clean git archive, an offline build environment and an installation outside the checkout. The browser walk then started the installed server. The distribution version is inherited from the repository. No package was published.

```text
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
Verified all five assets in installed wheel
Designer browser walk passed
```

A separate installed CLI exercise opened a temporary SQLite file, submitted twelve version 1 simulations on a four-thread client pool and saved a version with an increased threshold. The test restarted the process on the same file, checked the original editor key and read every run with the new auditor key.

```text
12 pinned simulations on four clients, 6 interrupted, 6 manual review completions
Restart preserved 2 versions and 12 runs, expired link returned 401
```

## Python quality checks

License headers, Black, isort, Flake8, mypy and Bandit ran on the implementation. No Python file changed after ab3490a. The dependency set did not change. A fresh advisory audit is a release prerequisite. The offline package inventory did not query advisories.

```text
All 210 files have proper license headers
All done! ✨ 🍰 ✨
210 files would be left unchanged.
0
Success: no issues found in 210 source files
CHECKS_OK
```

## Full Python regression

Archive ab3490a, private PostgreSQL 17.12 Unix socket, NATS 2.10.29 loopback and both MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL enabled. Subsequent implementation changes touched browser assets and JavaScript tests only. The full run used the earlier assets. The focused checks above exercised the corrected assets. The existing pytest-asyncio fixture scope warning remains.

```text
$ python -m pytest -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
4965 passed, 7 skipped, 5 subtests passed in 329.97s (0:05:29)

```
