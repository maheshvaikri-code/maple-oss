# Studio workbench security review

**G5 signed off for local use at 8bdcae3..f24bedc.** No blocking findings against the [brief](../briefs/studio-workbench.md) and [plan](../plans/studio-workbench.md). Browser interaction checks belong to QA.

## Trust boundaries

The protected assets are workflow authority, workspace records and reviewer credentials. Browser requests and imports could expose another workspace, execute supplied input or authorize a stale decision.

- The HTTP handler requires loopback Host, matching Origin, a bearer credential and bounded JSON. Workspace actions require StudioData. Directory administration has a separate source. History and timelines use read-only parameterized SQL with a server-selected workspace, canonical run IDs and bounded pages. Timeline output omits reasons and principals. Observe scores use the tenant-bound ledger.
- Only the disposable reviewer launcher installs the approval callback. The handler rejects identity mode and other roles. The callback checks the operator and workspace, limits failed key attempts to five and compares a separate random key in constant time. A dedicated database principal approves an exact pending revision. Concurrent attempts yield one transition. Uncertain effects remain blocked.
- **Custody limitation.** The lab operator sees both credentials in one launch record. Keep this record private. The exercise establishes separate credentials and database roles only. Independent human custody would require a different delivery process.
- The author-only sandbox uses fixed synthetic handlers and the optional sample Bot. Connect reads operation metadata. Mailbox parsing never sends a message. Recovery passes bounded text and supplied digests to the existing workspace verifier. Operators must source the digests independently. No browser-selected server path, promotion operation or provider call was introduced.
- The local Web report reader caps file size and row count, checks displayed fields and uses text nodes. The sandbox HTML template is fixed. No new executable user input, persistent browser store or request logging was found.

## Local evidence

The initial focused run skipped two PostgreSQL cases. Enabling the local cluster exercised both.

```text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -rs --no-cov -q tests/test_studio_{approval,history,sandbox,workbench,telemetry}.py
============================== 52 passed in 2.36s ==============================
$ python tools/check_secrets.py --base "$(git rev-parse 8bdcae3)"
Secret scan clean across 8 commit(s).
```

Applied the same has_secret scanner to tracked and nonignored untracked regular files.

```text
Working tree files 2663 findings 0
$ python -m pip check
No broken requirements found.
$ cd apps/maple-web && npm audit --offline
found 0 vulnerabilities
```

No dependency or lock changes. Ran pip-audit with socket connections disabled and an in-memory requests adapter reading cached PyPI responses for all 24 pins dated December 25. The existing lock lacks artifact hashes. Neither offline audit verifies current advisories. Refresh both before release.

```text
$ pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
```

## Credential separation follow-up at 5ea5299

**Signed off for f24bedc..5ea5299.** The server marks an action refusal only after session authorization and the lab-only route check. The browser keeps a session only for a marked refusal on the lab endpoint in key mode with the reviewer feature enabled. An ordinary 403 still clears the active Studio session. Queue restoration uses known names only. No dependency changes.

I exercised the disposable lab directly over loopback HTTP, using the same pending revision across refusals. The output below shows Python representations of the decoded responses. The updated Playwright scenario covers continuing after a refused key.

```text
invalid bearer 403 {}
approval as bearer 403 {}
author as reviewer 403 {}
author endpoint 403 {}
session as approval 403 {'reviewRefused': True}
revision unchanged after denials, approval 200, replay 409
$ python tools/check_secrets.py --base "$(git rev-parse f24bedc)"
Secret scan clean across 1 commit(s).
```
