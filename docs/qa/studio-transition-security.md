# Studio transition security review

G5 · Class M · Security Reviewer · `c4bc021b..6e8d5192`

**No security findings in the change. Ship sign-off pending hosted dependency audit.** Require the candidate’s Security Scan evidence for the Web advisory check and strict Python audit before release. No network or services were used in this review. No manifest or lockfile changed.

The assets are the authenticated workspace and unsent draft. The risk is acting on cached policy data during navigation or restoring focus after sign-out. In `tools/studio/studio.js`, the existing busy and loading checks still guard delegated actions. The transition changes only inertness, busy state and focus. Cleanup runs on success and failure. Sign-out remains outside main, clears the session and hides the body. The new focus call checks the session. The 15-second fetch timeout, 403 handling, write paths, confirmation and polling guards are unchanged. The CSS is a display aid only.

The Playwright route holds one snapshot, continues it in finally and separately simulates a 503. It introduces no new credential logging, external destinations, untrusted markup or dynamic execution. Browser execution belongs to the separate QA report.

Local evidence with a clean working tree before writing this report

~~~text
$ git rev-parse --short=8 HEAD
6e8d5192
$ git status --porcelain
$ python tools/check_secrets.py --base "$(git rev-parse c4bc021b)"
Secret scan clean across 2 commit(s).
$ git diff --check c4bc021b..6e8d5192
$ git diff --name-only c4bc021b..6e8d5192 | grep -Ec '(lock|requirements|package.json|pyproject)'
0
~~~

**Follow-up decision for `6e8d5192..faaff7c5`** — No security findings in the test changes. Ship sign-off remains pending the hosted dependency audit.
