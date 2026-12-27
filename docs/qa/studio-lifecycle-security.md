# G5 security and privacy review of Studio lifecycle

[ROLE: Security Reviewer] · Class L · 2026-12-27 · enterprise and startup enabled

**Security pass for the trusted synthetic lab only.** Reviewed `f897239..f312be5` against the [brief](../briefs/studio-lifecycle.md), [plan](../plans/studio-lifecycle.md) and [ADR 240](../adr/240-studio-lifecycle.md). No blocking security findings. The separate G4 recovery finding still needs its own resolution. This sign-off excludes production, remote site harnesses and physical qualification.

## Findings and boundaries

- **Controller access.** The CLI creates an exclusive 0600 file in an owner-only directory and checks ownership, permissions and link count on read. Keep ancestors trusted and stable through use. PostgreSQL retains SHA-256 digests of random 32-byte credentials for reuse prevention. Acquisition compares the digest in constant time and checks the binding. Revocation and rotation expire the leader under the ledger lock. Authorization checks owner, epoch, expiry, pause and exact typed reservation before dispatch. Already authorized arithmetic may complete. Stale settlement fails. The database owner and gateway remain trusted.
- **Managed actions.** Studio authenticates the session and checks the role before dispatch. The authority requires a matching version, an independent reviewer and a live 120-second proposal. Values use SQL parameters. The extra loss predicate is a fixed literal. The CLI limits JSON to 65,536 bytes and depth five. Browser controls submit only operation and version. Reports expose counts, control state and up to 20 action, time and version records. No token, digest, actor, job value or host binding appears in that projection.
- **Privacy limitation.** The private event table retains opaque member references for accountability. Staging records the generic operator role. The 20-event display limit leaves older rows intact. Full events and historical credential digests persist for the database lifetime. Keep the synthetic authority, WAL and backups restricted. Real user enrollment would require a retention and deletion policy covering those copies. No new third-party flow or dependency appears in this change.
- **Bandit B404 and B603, low, reviewed.** The subprocess import and launch in `tools/_studio_residents.py:6,58` implement required process isolation. The command uses an argument vector with a fixed isolated interpreter script or the existing pinned SSH builder. The latter validates host, IPv4 address, user, port and protected files and disables forwarding. The binding is checked on provisioning. Job values travel over the pipe. The child receives a restricted PATH. Neither finding warrants suppression or a code change for the specified lab.

## Local evidence

Ran `bandit -q $(git diff --name-only f897239..f312be5 -- 'tools/*.py')`. The two low findings produced a nonzero result.

~~~text
Total lines of code: 1369
Total lines skipped (#nosec): 0
Total issues (by severity):
        Undefined: 0
        Low: 2
        Medium: 0
        High: 0
Files skipped (0):
~~~

A targeted private-key header, AWS, GitHub and API token pattern scan of additions in `git log -p f897239..f312be5` returned `0`. The same tracked-tree scan identified two test assertions and one AWS example in tests. No credential material identified. Gitleaks was unavailable.

Ran `python -m pytest -p no:cacheprovider -q -o addopts='' tests/durable/test_lifecycle_runtime.py::test_credential_files tests/test_studio_residents.py tests/test_studio_control.py`. Pytest warned about the unset asyncio fixture loop scope.

~~~text
...............                                                          [100%]
15 passed in 2.19s
~~~

Ran `python -m pip check` and `pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` with network connections disabled and cached responses only. The unchanged lock lacks artifact hashes. Refresh advisory data before release.

~~~text
No broken requirements found.
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~

## Incremental G5 review at 1ef30ec

**Security pass for the same synthetic lab scope.** The only production change in `f312be5..1ef30ec` rotates placement among free, skill-compatible hosts inside the existing locked claim. The query restricts eligible jobs to the skills available in that set. Tenant quota, lease, authorization, host binding and retry limits remain intact. The regression test covers reaching a third host and distributing subsequent jobs. No new credential, data flow, dependency or logging path. The earlier recovery concern has a corresponding fix. G4 owns functional verification.

The same outgoing additions scan returned `0`. Ran `bandit -q tools/_studio_lifecycle.py` and `git diff --check f312be5..1ef30ec`.

~~~text
Bandit exit 0
Diff check exit 0
~~~
