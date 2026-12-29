# G4 review of Studio draft navigation

**Code Reviewer · 2026-12-29 · Pass** for `c4bc021b..6e8d5192` against the [brief](../briefs/studio-transition.md) and [plan](../plans/studio-transition.md).

## Findings and scope

No blocker, major, minor or nit findings. The change confines the busy and inert state to returns from monitoring to snapshot views. The CSS reserves action space while hiding buttons. The finally block restores interaction after either result and avoids moving focus after session loss or when the user focused another control. Workbench bypasses the snapshot. Polling, draft mutation, authorization and confirmation paths are unchanged.

The regression holds the snapshot until it checks the retained path, inert main region and absence of a reachable Discard button. It releases the gate in finally, checks focus and both discard steps, then exercises a 503 and Retry. No timeout increase. Pilot guidance and changelog match the behavior.

## Executed evidence

Offline checks with `python -m tools.design_references`, `node --input-type=module --check < tools/studio/studio.js`, `node --check apps/maple-web/tests/studio-operations.mjs` and `git diff --check c4bc021b..6e8d5192` with a success marker produced

~~~text
26 design references verified
Syntax and whitespace checks passed
~~~

An inline Node test loaded the reviewed act function and stylesheet into offline Playwright Chrome with a minimal DOM and a deferred refresh stub. It checked visibility, focus exclusion during the wait, cleanup, focus restoration, session loss, preserved exit focus and the Workbench exception.

~~~text
1.61.1
normal passed
signout passed
otherfocus passed
workbench passed
~~~

G5 retains responsibility for live native and pilot journeys and full visual verification. This isolated test used no application service.

**G4 follow-up · 6e8d5192..faaff7c5 · Pass.** No findings. The tests now verify draft retention through failure and retry before confirming discard, and check pilot sign-in and Workbench readiness explicitly.
