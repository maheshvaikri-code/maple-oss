# Workspace 47 independent QA

**G5 QA pass** for 706b6dd8..d5ed767b, 2026-12-29. No blocking findings in the focused checks against the brief, plan and ADR 260. Security sign-off and repository-wide checks are separate.

## Acceptance checks

| Brief | Executed check | Result |
|---|---|---|
| 1 | Real launcher killed after submission and approval, then restarted with the same store. Tested old keys, retained receipt, corrupt and unsafe files, competing writer, failed replacement and live changes. Also ran the ephemeral launcher. | Passed. Old keys refused, exact submitted text and receipt recovered. |
| 2 | Concurrent continuations, stale parent, miss, runs 7–9, retry after approval, rejected revision and reviewer projection. Additional durable trial used 500-character Unicode questions through thread 50. | Passed. Thread 51 refused and replay at capacity left identical file bytes. Reviewer history absent. |
| 3 | Local HttpAgent, strict event decoding, truncated stream and dropped approval response. | Passed. Two linked revisions decoded. One approval and one interrupted run, with state restored. |
| 4 | Unauthorized and malformed metric requests, exact counts including replay and errors, Chrome walkthrough in separate contexts. | Passed. Only requests, errors and lookups returned. Unsent text retained and sign-out cleared the view. |

## Evidence

Ran with PATH prefixed by /tmp/maple31/env/bin and PYTHONPATH set to the repository root. Both focused pytest runs emitted a pytest-asyncio deprecation warning about the unset default fixture loop scope.

```text
$ pytest -o addopts= -q tests/test_workspace*.py
90 passed in 0.74s
$ pytest -o addopts= -q tests/test_workspace*.py
90 passed in 0.62s
$ python -m tools.design_references
26 design references verified
$ node /tmp/maple46/client/check47.mjs
RUN_STARTED TOOL_CALL_START TOOL_CALL_ARGS TOOL_CALL_END TOOL_CALL_RESULT TEXT_MESSAGE_START TEXT_MESSAGE_CONTENT TEXT_MESSAGE_CONTENT TEXT_MESSAGE_END STATE_SNAPSHOT RUN_FINISHED
HttpAgent 1.0.9 verified two linked runs, handbook tool result and both snapshots
$ node /tmp/maple-docrefresh/web/qa47.mjs
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.
```

Additional local probes produced the following output.

```text
8 Unicode turns, 640x450 at 2x, continue hidden: true
threads 49
threads 50
thread 51 refused
threads after reopen 50
```

The Chrome run used a copy of apps/maple-web/tests/workspace.mjs. Inspected captures at 1440, 1280 and 360 CSS pixels across light and dark states. The extra probe used a 640 × 450 viewport at device scale factor 2 to approximate 200% zoom. Long Unicode text wrapped within the focused heading. Native browser zoom and screen reader behavior were not independently tested.
