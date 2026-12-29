# Studio policy retry security review

G5 · Class M · Security Reviewer · `b5b5e252..86f5d310`

**No security findings in the patch. Ship sign-off pending hosted dependency audit.** Require the candidate’s Security Scan Web advisory evidence and strict Python audit with validated report. This offline review used no network or services. No dependency files changed.

The assets are the authenticated workspace and retained draft. The risk is acting on cached policy data during a manual refresh. In `tools/studio/studio.js`, Retry requests the snapshot once. The shared guard sets inertness before the read and releases it in finally, including after a failed read. Focus restoration requires a session. The delegated loading and busy checks, 15-second timeout, authentication, 403 handling, write paths, confirmation and automatic refresh remain unchanged. The browser guard grants no authority.

The Playwright helper intercepts one snapshot per invocation and releases it in finally. The test retains the 503 and confirmation checks. No new external input, dynamic execution, credential logging, or untrusted markup appeared in the diff. Browser results belong to the separate QA report.

Local evidence

```text
$ git rev-parse --short=8 HEAD
86f5d310
$ PYTHONDONTWRITEBYTECODE=1 python tools/check_secrets.py --base "$(git rev-parse b5b5e252)"
Secret scan clean across 2 commit(s).
$ git diff --check b5b5e252..86f5d310
$ git diff --name-only b5b5e252..86f5d310 | grep -Ec '(lock|requirements|package.json|pyproject)'
0
```
