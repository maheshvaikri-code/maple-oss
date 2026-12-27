# G5 security review of Management Studio

**Local engineering sign-off with the precision correction below.** Reviewed 824ab76..85cf50b against the [brief](../briefs/management-studio.md), [plan](../plans/management-studio.md) and [ADR 230](../adr/230-management-studio.md). No production access or external checks.

## Exact approval

**Medium, resolved after 85cf50b, criterion 3.** Phase 11 accepts 19-digit integer expiries and bigint versions. In `tools/studio/studio.js`, `api()` parses those integers as JavaScript numbers. The comparison, full proposal and draft copy can therefore lose precision. A reviewer can see a different expiry from the value pinned by the server. Blocking edits to dates beyond year 9999 leaves inspection and unrelated draft edits affected. The observed Node round trip was

~~~text
$ node -e 'console.log(JSON.stringify(JSON.parse("{\"expires_at\":9007199254740993}")))'
{"expires_at":9007199254740992}
~~~

The corrected working tree (tools/management_studio.py blob 11adfd5) checks integers recursively on input and output, returns HTTP 422 before exposing an unsafe snapshot or inspection, and directs the user to the operator console. The regression test exercises both routes and accepts the maximum safe integer. The original commit alone does not pass this criterion. Repeating the targeted tests with this correction produced

~~~text
..........                                                               [100%]
10 passed in 0.65s
~~~

## Controls reviewed

- Only the three fixed asset routes are public on loopback. API requests require matching Host, Origin and a per-process bearer credential. JSON has size and depth limits, request workers and socket waits are bounded, and errors omit database details. Keep the terminal private because startup prints the key.
- Role checks precede operator access. PostgreSQL controls publication and the server rechecks the proposal confirmation. Read-only runtime queries bind the workspace. Tenant database isolation, provisioning restricted reader credentials and separate operator custody remain host responsibilities.
- Browser rendering escapes data fields. Downloads contain node aggregates and report context. Workflow payloads and identity grants stay out of exports. The disposable lab uses synthetic roles in a private socket directory.
- No package manifest or lockfile changes. Design downloads require explicit installation, fixed HTTPS host, destination containment and pinned digests. Bandit warned about the wording of the B310 suppression on that download. The operation relies on a trusted checkout and local skills directory.

## Local evidence

Ran the following targeted tests against the local lab. Pytest also warned about the existing unset asyncio fixture loop scope.

~~~text
$ python -m pytest -o addopts= -q tests/test_management_studio.py tests/durable/test_studio_data.py tests/test_design_references.py
.........                                                                [100%]
9 passed in 0.62s
$ python tools/check_secrets.py --base $(git rev-parse 824ab76)
Secret scan clean across 7 commit(s).
$ python -m pip check
No broken requirements found.
$ python -m pip_audit --dry-run --local
INFO:pip_audit._audit:Dry run: would have audited 91 packages
No known vulnerabilities found
~~~

The dry run counted packages only. Current vulnerability advisory verification remains outstanding before release. Applied `tools.check_secrets.has_secret` to regular tracked and nonignored untracked files, excluding symlinks. The scan reported

~~~text
working files 2348 matches 0
~~~
