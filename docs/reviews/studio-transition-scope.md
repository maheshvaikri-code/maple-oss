# Studio transition scope review

**Project Reviewer · Class M · c4bc021b..6e8d5192 · Scope approved.** No scope findings. Release remains pending completion of the [security review](../qa/studio-transition-security.md) requirements, a unanimous verdict and green candidate CI.

## Acceptance evidence

I compared the [brief](../briefs/studio-transition.md) and [plan](../plans/studio-transition.md) with all seven changed files. The only runtime changes are Studio JS and CSS. The transition covers both monitoring pages that share the snapshot refresh. Workbench retains its exception. Authentication, permissions, polling, writes and the confirmation handler are unchanged. The pilot guide and Unreleased changelog describe the correction.

- The Operations regression holds a snapshot while checking the retained `/v1/jobs` draft, busy state, inert main and inaccessible Discard action. It then verifies focus and draft content, uses both discard steps and exercises a 503 followed by Retry. No timeout increased.
- [G4](studio-transition.md) records separate browser checks for keyboard exclusion, focus recovery, sign-out, other focused controls and Workbench.
- [Independent QA](../qa/studio-transition-independent.md) verified the native journey, pointer hit testing, keyboard focus, sign-out and zero Workbench snapshot requests. The 503 test covers recovery after discard. It does not exercise preservation of an active draft on failure.
- The original regression and corrected native journey produced the excerpts below. The isolated pilot succeeded after earlier startup and author failures. The earlier failures remain relevant for concurrent runs.

Local checks and recorded excerpts

~~~text
$ git diff --shortstat c4bc021b..6e8d5192
 7 files changed, 59 insertions(+), 2 deletions(-)
$ git diff --check c4bc021b..6e8d5192 && node --input-type=module --check < tools/studio/studio.js && node --check apps/maple-web/tests/studio-operations.mjs && echo 'Syntax and diff checks passed'
Syntax and diff checks passed

red.log
1 !== 0

native.log
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.

full.log
6878 passed, 7 skipped, 5 subtests passed in 387.46s (0:06:27)

isolated1
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
~~~

**Scope approved through `faaff7c5`.** The tests now check draft retention across the 503 and Retry before both discard steps, closing the earlier coverage gap. Pilot readiness checks and diagnostics remain within verification scope. The native and both isolated pilot logs record success. Release conditions above still apply.
