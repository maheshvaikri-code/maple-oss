# MAPLE Web code review · b186465..f18332d

Code Reviewer · G4 · 24 December 2026 · [Brief](../briefs/maple-web.md) · [Plan](../plans/maple-web.md)

**Pass for G5.** No blockers or major findings for the local pilot.

## Findings

| Severity | Location under apps/maple-web | Finding | Suggested fix | Resolution |
|---|---|---|---|---|
| Minor | src/app.ts, start and checkpoint | Restore tells the operator to run a comparison. Running immediately leaves that instruction on screen even after the results appear. The browser test edits inputs first, which clears the notice. | Clear the notice when a valid comparison starts. Test a run directly after Restore. | Fixed and verified at f18332d |

## Scope and checks

I traced the closed mailbox shape and reply binding against Core, worker startup and cleanup, timeout and cancellation, tie ordering, checkpoint validation and commit handling, and the Observe field whitelist. The server serves fixed assets on IPv4 loopback. The changed paths leave the existing Python runtime untouched. I reviewed the browser and Core test code. I also ran the Chrome and Core smoke test after the fix. I did not test with a screen reader.

From `apps/maple-web`, `node_modules/.bin/tsc --noEmit` exited 0 without diagnostics. Excerpts from two independent runs of `node --test tests/*.test.mjs` follow.

```text
ℹ tests 22
ℹ suites 0
ℹ pass 22
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 66.19075

ℹ tests 22
ℹ suites 0
ℹ pass 22
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 65.1445
```

## Follow-up at f18332d

The new browser assertion runs the restored comparison without editing any inputs, waits for the no-match result and verifies that the notice is empty. The fix clears the message after input validation. All findings are closed.

From `apps/maple-web`, `PYTHONDONTWRITEBYTECODE=1 node tests/browser.mjs` produced

```text
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
```
