# Studio policy retry scope review

**Project Reviewer · Class M · b5b5e252..86f5d310 · Scope approved.** No missing or unrelated changes found against the [brief](../briefs/studio-retry.md) and [plan](../plans/studio-retry.md). [G4](studio-retry.md) passed. G6 entry remains pending independent QA, [hosted security audits](../qa/studio-retry-security.md), a unanimous filed verdict and green candidate CI.

## Acceptance evidence

- The shared refresh in `tools/studio/studio.js` makes a cached Access policy workspace inert and busy during manual reads. The toolbar calls this same path. The monitor transition still guards snapshot views and excludes Workbench. The guard clears after loading ends, including on failure. Automatic polling, sign-in, write authority and timeouts are unchanged.
- The Operations regression holds both the return snapshot and Retry after a simulated 503. It checks the retained draft, unavailable Discard action, busy state, inertness and focus recovery before exercising discard confirmation. The [qualification record](../qa/studio-retry.md) shows the failing Retry assertion before the fix and successful Chrome, native PostgreSQL and pilot journeys afterward. Toolbar coverage here comes from inspecting the shared call path. I did not rerun browser or database services.
- The pilot guide and Unreleased changelog explain when controls become available. The other two changed files record scope and plan.

Local review checks

~~~text
$ git diff --shortstat b5b5e252..86f5d310
 6 files changed, 46 insertions(+), 37 deletions(-)
$ git diff --check b5b5e252..86f5d310 && node --input-type=module --check < tools/studio/studio.js && node --check apps/maple-web/tests/studio-operations.mjs && echo 'Syntax and diff checks passed'
Syntax and diff checks passed
~~~
