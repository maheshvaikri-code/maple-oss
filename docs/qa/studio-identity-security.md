# G5 security review of Studio identity

**Signed off for local engineering use.** Reviewed 8b31e32..a50d657 and the Retry-After change in 1b5499e against the [brief](../briefs/studio-identity.md), [plan](../plans/studio-identity.md) and [ADR 231](../adr/231-studio-identity.md). No blocking findings for one operator on a trusted private workstation. No external calls or release approval.

## Controls and limits

- The assets are operator credentials, workspace data and approval authority. A wrong identity, replayed sign-in or stale session could otherwise authorize a decision. Studio pins the tenant, workspace, database login and role at startup and rechecks bearer access after reading each request. The server checks the action role before dispatch. PostgreSQL retains approval authority.
- The loopback endpoint checks Host and POST Origin, bounds request size and JSON depth, suppresses request logging and returns generic errors. Login scope metadata is visible before authentication to local callers. Browser code renders that metadata as text, removes callback parameters and stores only the tab binding in session storage. Keep a private browser profile.
- Enrollment displays the setup key on a private terminal and creates a new restricted file. Loading checks owner, mode, type and link count on the opened descriptor. Protect the parent directory and backups because the verifier and authenticator seed share a file. Local verification serializes scrypt and current-step consumption. Replay state and attempt limits reset when the process exits.
- OIDC binds state to the tab and origin, consumes it before exchange, and verifies PKCE flow, pinned RS256 key and identifier, issuer, subject, audience, authorized party, timing, nonce and MFA. Direct HTTPS uses a socket timeout and bounds response bytes. Only the synthetic lab uses a temporary local trust anchor. Issuer configuration and MFA policy remain administrator responsibilities.
- Background checks do not extend idle time. Reauthentication replaces the session. Sign-out revokes it locally. Provider sessions and already dispatched database work require separate operator attention.

## Local evidence

The targeted run included the existing pytest-asyncio warning about unset fixture loop scope. The HTTP tests were repeated after the retry header change.

~~~text
$ python -m pytest -o addopts= -q tests/test_studio_auth.py tests/test_studio_oidc.py tests/test_studio_identity.py tests/test_management_studio.py
..............................................................           [100%]
62 passed in 3.96s
$ python -m pytest -o addopts= -q tests/test_studio_identity.py
.....                                                                    [100%]
5 passed in 1.89s
$ python tools/check_secrets.py --base $(git rev-parse 8b31e32)
Secret scan clean across 5 commit(s).
$ python -m pip check
No broken requirements found.
~~~

The working tree scan used tools.check_secrets.has_secret on regular tracked and nonignored untracked files, excluding symlinks.

~~~text
working files 2371 matches 0
~~~

The durable CI lock adds PyJWT 2.15.1 from the existing security extra. I ran pip-audit with -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off using an in-memory HTTP adapter that read cached PyPI responses with network connections disabled. All 24 pins had records dated 25 December 2026 UTC. The advisory result applies to that snapshot only. Refresh before release. The warning concerns the existing lock format, which pins versions without artifact hashes.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
~~~
