# MAPLE Time Travel qualification · 30 December 2026

## Reproduction

Local macOS, Python 3.12.16, PostgreSQL 17.12, Chrome with repository Playwright, local axe, NATS and the harness drill. No site database, provider, remote host or customer data. Use the [launcher guide](../time-travel.md) and the application workflow for setup. The independent [QA](time-travel-independent.md), [security](time-travel-security.md) and [code](../reviews/time-travel.md) reports cover the reviewed implementation. Subsequent test additions exercise damaged outputs, failure after an insert and 448 supplier cases.

| Phase | Evidence |
|---|---|
| 58 | Captured the approved four-stage Durable run, started another Python interpreter and retrieved the same nested draft from the same database. |
| 59 | Disabled step execution in tests. Replayed all four frames. A changed source output or approval prevents recapture. A corrupt journal returns 503. |
| 60 | Six concurrent callers converged on one child. Two listeners returned identical responses. Repeating the same key and changing the intent failed. A forced error after insert rolled back and allowed an exact retry. |
| 61 | Checked 448 combinations across two checkpoints, eight budgets, seven deadlines, two agents and two model styles. Included thresholds with no qualifying offer. |
| 62 | Wrong key, origin, tenant, unsupported routes, live model, tool, approval override and malformed indices were refused. No inherited approval. |
| 63 | Ran the guide example against a fresh lab. Alder to Birch increased price by $200 and shortened delivery by three days. The detailed fixture added 40 tokens and 80,000 nanoUSD in the browser comparison. These are synthetic rates. |
| 64 | Inspected 24 captures across both themes, original and comparison views, 1440, 1280, 640, 390 and 320 pixels plus 200% CSS zoom. Checked axe, reduced motion, keyboard focus, empty and unavailable states, lost reply, stale data and logout. [Example](time-travel.png). |
| 65 | A worker exited during Offers. A fresh worker reclaimed generation two. A restarted listener denied the old key. The journal reached 33 records and refused the next branch while allowing an exact retry. Stopping the launcher removed the socket. |

## Selected local output

The focused run used a private PostgreSQL socket and loopback NATS. Test paths are relative to tests/.

~~~text
test_time_travel.py test_travel*.py test_gate_workflows.py test_workspace_runtime.py test_management_studio.py durable/test_graph.py autonomy/test_workflow_replay.py observe/test_ledger.py
97 passed in 20.24s
~~~

The browser runs used MAPLE_AXE_PATH pointing to the local axe script. Time Travel was run again after correcting JSON field order. The other profiles exercised the shared listener.

~~~text
Time Travel · login, replay, stale recovery, exact retry, nested comparison, layouts and logout passed
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
~~~

Black, isort, flake8, mypy and Bandit at medium severity or higher ran on changed Python files. The local wheel was built offline with cached setuptools from a temporary source export. The launcher and Studio require the checkout. A separate launch used the host default temporary directory.

~~~text
11 files would be left unchanged.
0
Success: no issues found in 11 source files
26 design references verified
All 243 files have proper license headers
README has all 5 required sections
Successfully built maple-oss
Fresh launch: recorded
Socket disposed: True
~~~

Python emitted a pytest-asyncio configuration deprecation warning. The wheel build warned about the license classifier. No manual screen reader, physical device, cross-host trial, hosted CI, current advisory feed, long soak or publication was included. The index is bounded per tenant and only survives while the database remains available.

## Repository regression

The local repository run used Python pytest with -o addopts= -q -rs, isolated PostgreSQL, loopback NATS and the harness drill. It started during integration. The 97-test focused run covers subsequent Python test and CI check changes. Chrome separately verified the corrected replay behavior. Counts overlap.

~~~text
7221 passed, 7 skipped, 5 subtests passed in 439.49s (0:07:19)
waiting for server to shut down.... done
server stopped
~~~

Two broker cases needed the NATS driver to be unavailable. Another two concerned enforcement excluded by the transport policy. Three serialization cases required protobuf, which was absent. No Time Travel case was skipped. This evidence supports the [local preview](../releases/time-travel-preview.md) only.
