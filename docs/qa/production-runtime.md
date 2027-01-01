# Production runtime verification · 2027-01-01

Local POSIX checkout, Python 3.12, private disposable PostgreSQL clusters, synthetic records, loopback HTTP provider and repository Playwright. The managed browser fixture runs a separate worker process. No remote client or live provider. The application tests selected for this change were run with default pytest exclusions cleared. For reproduction use only disposable PostgreSQL credentials and MAPLE_TEST_POSTGRES=1.

~~~sh
python -m pytest -o addopts= -q -rs tests/test_production*.py tests/test_management_studio.py tests/test_studio_{catalog,project_router,receipts,review,sandbox,submissions,workflow_plan,workflow_library,identity}.py tests/designer tests/durable/test_graph_runtime.py
cd apps/maple-web
for name in production graph-runtime workflow-project workflows navigation graph-designer
do
  node "tests/studio-$name.mjs" || exit 1
done
~~~

Captured output excerpts

~~~text
219 passed in 14.99s
Production Studio passed · managed MFA, readiness, distinct release roles, durable worker, pause, observer receipt
Graph runtime passed · typed inputs, approval, disconnect, recovery, lost receipt, both themes and reflow
Workflow projects passed · scoped save, stale edit, independent review, run, replay, restart and expired authority
Workflows passed · author, cost trace, revision, import rejection, comparison, independent approval and completed steps
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
All done! ✨ 🍰 ✨
15 files would be left unchanged.
Success: no issues found in 15 source files
26 design references verified
README has all 5 required sections
All 262 files have proper license headers
Web audit passed.
Python audit covered 72 packages.
~~~

The Python and web report checks used existing audit evidence. Refresh dependency scans for the release build. pytest-asyncio warned about its future loop scope default. The browser matrix included both themes, 1280 and 1440 widths, narrow reflow and enlarged layouts. [Inspect the active release](production-runtime.png).

Regression cases include missing grants, stale approval, lost worker registration, rollback, direct submissions while paused, repeatable-read enrollment, foreign trigger attachment, interval deduplication, and receipt recovery. The text worker exercises the SDK against an authenticated fixture, checks blank and padded oversize denials before provider dispatch, and verifies that a redirect yields needs_reconciliation. Connect used an in-process operation. No production load, live billing, provider failover, remote host test or 24-hour soak.
