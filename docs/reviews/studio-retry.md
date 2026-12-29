# G4 review · Studio policy retry

Code Reviewer · 2026-12-29 · b5b5e252..86f5d310 · [Brief](../briefs/studio-retry.md) · [Plan](../plans/studio-retry.md)

**Pass.** No findings. Manual Access policy snapshots guard the cached draft before clearing the status message. Retry and toolbar refresh share that path. The finally block releases both attributes and restores focus only when the session remains active and focus fell back to the body. Monitor exits still guard other snapshot views and exempt Workbench. Polling, initial sign-in and write authority are unchanged.

The browser regression holds both navigation and Retry requests, releases each in finally, and retains the stale state, draft, focus and Discard confirmation checks. Timeouts are unchanged. The pilot guide and changelog match the change.

## Evidence

Ran `python3 -m tools.design_references`, then `git diff --check b5b5e252..86f5d310 && node --check tools/studio/studio.js && node --check apps/maple-web/tests/studio-operations.mjs && echo 'Diff and syntax clean'`.

```
26 design references verified
Diff and syntax clean
```

Ran an offline Node stdin probe with Playwright 1.61.1 and Chrome. The first minimal fixture omitted Studio CSS and data-action markup, so the role count check failed with `1 !== 0`. Repeated with studio.css, #main and the Discard data-action. The probe executed refresh from studio.js with held API promises and stub rendering, checking inert, busy, loading, Discard visibility, stale state and focus recovery. Here a means automatic refresh and m means returning from monitoring.

```
Access policy { a: false, m: false, fail: true, blocked: true } OK
Access policy { a: false, m: false, fail: false, blocked: true } OK
Access policy { a: true, m: false, fail: false, blocked: false } OK
Home { a: false, m: true, fail: false, blocked: true } OK
Home { a: false, m: false, fail: false, blocked: false } OK
```

G5 owns the full native PostgreSQL journey and screenshot matrix. This isolated G4 review did not start services or run that journey.
