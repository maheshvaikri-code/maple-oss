# Registered workflow operations verification · 2027-01-01

Local synthetic data, isolated PostgreSQL and loopback model test server. [Code review](../reviews/production-operations.md) · [Security review](production-operations-security.md) · [Independent QA](production-operations-independent.md) · [Release procedure](../releases/production-operations.md)

## Regression

The initial helper mutation assertions failed as expected. After including both functions in the definitions digest, the evidence and restore drill succeeded.

~~~text
2 failed, 4 passed in 4.48s
7 passed in 9.05s
~~~

Combined run with MAPLE_TEST_POSTGRES, MAPLE_GRAPH_RESTORE and MAPLE_TEST_HARNESS_DRILL set to 1 in a disposable test environment. Use the private test database settings from the repository durable test setup. Never point these tests at an existing service database.

~~~sh
python -m pytest -o addopts= -q -rs tests/durable tests/test_production*.py tests/test_management_studio.py tests/test_studio_{identity,directory,project_router,submissions,workflow_plan,workflow_library}.py tests/test_observe*.py tests/observe tests/operations tests/test_agents_*.py tests/connect tests/designer
~~~

~~~text
2497 passed in 134.98s (0:02:14)
~~~

This selection exercises grant changes during blocked writes, stale decisions, missing workers, incomplete pilots, invalid signed evidence, cost and age limits, provider suspension and credential replacement. Both JSON examples in the [campaign guide](../production-rollout.md) generated two manifests. All four passed host validation. Triage verification used the actual local handlers.

~~~text
triage@r7 2
{"cases": 4, "passed": true}
answer@r8 2
~~~

## Chrome and Playwright

Ran studio-production, studio-graph-runtime, studio-workflow-project, studio-workflows and studio-navigation with Node from apps/maple-web/tests. Reviewed operator and decision screenshots in the charcoal and off-white themes, including compact layouts and zoom. A manual screen reader trial remains open.

~~~text
Production Studio passed · managed MFA, readiness, distinct release roles, durable worker, pause, observer receipt
Graph runtime passed · typed inputs, approval, disconnect, recovery, lost receipt, both themes and reflow
Workflow projects passed · scoped save, stale edit, independent review, run, replay, restart and expired authority
Workflows passed · author, cost trace, revision, import rejection, comparison, independent approval and completed steps
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
~~~

## Static checks

Black, isort, Flake8 and mypy covered the changed Python files. Bandit reported no findings in changed implementation files.

~~~text
17 files would be left unchanged.
Success: no issues found in 17 source files
README has all 5 required sections
All 262 files have proper license headers
26 design references verified
Python audit covered 72 packages.
No known vulnerabilities found
Web audit passed.
~~~
