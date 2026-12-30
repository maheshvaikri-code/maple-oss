# Independent Workspace QA · Phase 50

**G5 QA passed** · 30 December 2026 · QA Engineer · `1dc8cebc..f1f23fc6`. Synthetic loopback only. Security review is separate.

| Brief | Verification | Result |
|---|---|---|
| 1 | Temporary PostgreSQL, two gateways and three worker processes. Terminated router after claim, replacement claimed generation two. Tested conflicting input, author and tenant isolation, restart and replay. | Passed |
| 2 | Stubbed model only. Miss skipped inference. Tested malformed output, mismatched model, single call after retry, unverified source marker and Studio usage at 12 prompt tokens and 3,300 nUSD. | Passed |
| 3 | Observed redacted progress before draft, timeout and cross-gateway resume. Tested reviewer denial, exact approval, revision conflict, budget checks, SDK replay, aborted request and malformed frames. | Passed after zoom correction. |
| 4 | Launch, monitoring, retention, recovery, rollback and qualification guidance | Passed. Checked [operator guide](../workspace-runtime.md) at `3f01c389` against the local launch and delayed-stage procedure. |

## Commands and evidence

Used the plan's local environment, repository Playwright and Chrome. No external service, live model or screen reader session.

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -o addopts= -q tests/test_workspace_{engine,nodes,runtime,enterprise}.py
........................                                                 [100%]
24 passed in 16.77s
$ node apps/maple-web/tests/workspace-runtime.mjs
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
```

A separate probe passed one simulated response per completion count through the three real handlers with one prompt token. Output shows the count and synthetic nUSD cost or rejection.

```text
-1 rejected
0 100
511 153400
512 153700
513 rejected
False rejected
```

## Independent browser recovery

Started only router and researcher. Submitted from gateway A using Enter. Waited for the researcher's completion, then the actual timeout and keyboard focus on Refresh. Signed in as the same author through gateway B. Started evaluator, pressed Enter on Resume there and pressed Enter on Refresh in A. The booleans respectively indicate draft visibility, disabled Ask in A and B, then pending banner visibility.

```text
Empty Waiting
In flight Queued false
Stale Still waiting for workers. Refresh to resume this request. true
Gateway B Unfinished request · Can I return my order? true
Recovery You can return unused items within 30 days of delivery. Open your order and select Start a return. false
A You can return unused items within 30 days of delivery. Open your order and select Start a return. question retained  errors 0
```

Inspected completed-state captures in both themes at 1440, 1280, 640 and 360 pixels with reduced motion. At 1440 × 900 and 200% CSS zoom in the pending state, Researcher wrapped after “Research”, pushing the middle status below the other two. Low severity, all controls remained usable. Reproduced on `14591566` and returned to G3.

## Recheck

At `36cef7b7` repeated the delayed evaluator scenario and inspected the same pending state at 1440 × 900 and 200% CSS zoom. All three labels occupied one line each, with aligned statuses. The Chrome regression test also measured single-line names at 1280 and 1440 with 200% zoom. Resume and refresh returned the same draft with zero browser errors.

Rechecked the runtime browser test with the final status color adjustment in `f1f23fc6`. Inspected the eight updated captures. The test verified light and dark canvas and surface colors, orange #ff4a26 submit with #141415 text in both themes, and separate colors for draft status, activity and successful work. The test also exercised resuming a stale pending snapshot after commit. No unresolved QA findings for the local scope.

The guide covers disposable storage, process restart, Studio monitoring, lease expiry, unresolved inference and rollback to a separate Enterprise database. Tested startup and recovery with existing local dependencies. Did not install packages, run a live model or qualify production deployment.
