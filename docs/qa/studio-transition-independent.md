# Studio transition · independent G5 QA

**Pass for the native journey** · 2026-12-29 · c4bc021b..6e8d5192 · Chrome, repository Playwright, disposable native lab. No blocking findings. Pilot, broader regression and security sign-off are separate checks.

The native test held the snapshot after a real automatic Operations poll. The /v1/jobs draft remained in the busy, inert main region with no accessible Discard button. On release, focus returned to main and both Discard and Discard draft worked. A separate 503 cleared busy and inert, showed stale data and recovered on Retry. The failure case runs after discard, so it does not directly check draft retention across a 503.

Inspected Operations captures in both themes at 1440, 1280, 1280 at 200% and 390 with reduced motion. No visible overlap. The suite checked horizontal overflow.

`python -m tools.design_references` and `node apps/maple-web/tests/studio-directory.mjs --native` exited 0. Output excerpts follow.

```text
26 design references verified
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
```

A second in-memory Playwright probe used the native author login and draft setup. I counted snapshot requests on Operations → Workbench, returned to Operations, pressed Enter on Access policy and held the snapshot. I attempted to focus Discard, checked its center with elementFromPoint and accepted End session before releasing the request. Exit 0.

```text
Workbench snapshot count: 0
{ visibility: 'hidden', focused: false, hit: false }
Sign in visible with snapshot held: true
```

## Tests-only re-review · 6e8d5192..faaff7c5

**Pass.** The native test now verifies /v1/jobs during the 503 and after Retry before exercising both discard actions. This closes the retention gap above. Pilot sign-in now waits for the initial snapshot, checks HTTP 200 and verifies that Workbench exposes Submissions. Existing isolation and write assertions remain in place. No timeout increases or product changes.

I checked both modules with `node --check`, ran `git diff --check` and compared both pilot logs with `cmp`. All returned zero. I reviewed the supplied native.log, isolated1 and isolated2 without starting services. Native and matching pilot excerpts follow.

```text
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Pilot keyboard filter passed.
Pilot focus return passed.
Pilot failed and empty reads passed.
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
```
