# Phase 46 independent QA · e9653e62

**G5 QA decision — PASS for the private preview.** No blocking, major or minor behavioral defects reproduced in the focused checks against 30d59e23..e9653e62. Security review and wider regression qualification are separate.

| Brief | Executed check | Result |
|---|---|---|
| 1 | Launcher on 127.0.0.1, separate Chrome contexts, wrong key, sign out, origin checks | Passed. No page errors or external requests detected by the browser test. |
| 2 | Independent HTTP client in test_workspace_http.py decoded SSE and compared joined deltas to the saved draft. Chrome exercised password recovery, tracking and a Neptune question. | Passed. Cited matches and a miss with no submit control. |
| 3 | Competing author edits, literal HTML edit, rejection, resubmission, wrong role, concurrent and stale decisions, lost approval acknowledgment, reload | Passed. One approval request and matching receipt. An extra reviewer pressing Enter on Reject after approval saw Completed and regained focus on the subject. |
| 4 | Chrome with reduced motion, keyboard sign-in and question, failed refresh and retry, interrupted stream, screenshots in both themes at 1440, 1280, 640 and 360 CSS pixels | Passed. Controls remained visible or reachable by scrolling. The 640 × 450 viewport approximates 200% reflow on 1280 × 900. Native zoom was not exercised. ADR 259 and the plan describe the event subset and process lifetime. |

## Evidence

Ran from the repository root with the supplied Python 3.12 environment and the repository Playwright test copied to the local dependency directory. Pytest emitted an asyncio fixture scope deprecation warning.

```text
$ python -m tools.design_references
26 design references verified
$ pytest -o addopts= -q tests/test_workspace_*.py
.................................................................        [100%]
65 passed in 0.22s
$ node /tmp/maple-docrefresh/web/qa46.mjs
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, logout.
```

The second author saw the submitted reply and a separate local copy after conflict and rejection. I inspected the 360 px screenshot of this state. Logout cleared the local copy. An additional browser run printed the protocol version of each agent request plus the stale reviewer notice and focused element ID. Length probes for the unchanged Python modules are from 876271d3.

```text
1.0
This revision changed. Check the latest version. subject
1.0
1.0
id 0 False
id 1 True
id 63 True
id 64 True
id 65 False
content 0 False
content 1 True
content 499 True
content 500 True
content 501 False
draft 0 False
draft 1 True
draft 1499 True
draft 1500 True
draft 1501 False
```

**Low severity documentation discrepancy resolved.** The plan amendment now covers the observed protocolVersion "1.0" and the original example without it. Both forms passed the parser checks. External SDK interoperability was outside this independent run.
