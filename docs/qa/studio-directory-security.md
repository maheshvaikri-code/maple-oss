# G5 security review of the Studio directory

**Signed off for local engineering use** on the trusted single host described by [ADR 232](../adr/232-studio-directory.md). Reviewed 632d849..fcdd021 against the [brief](../briefs/studio-directory.md) and [plan](../plans/studio-directory.md). No blocking findings within that scope. External deployment and release remain outside this review.

## Boundaries checked

- The assets are operator access, approval authority and personal directory records. Stale sessions and unintended cross-organization access could expose records or enable unauthorized changes.
- The loopback administrator requires a separately bound MFA profile. The administrator object has no PostgreSQL connection and rejects policy actions. Operator requests recheck the shared session after body parsing. Writes require both the underlying database role and the current capability. A committed revocation denies the next protected request. Already dispatched work can finish.
- SQLite checks tenant, owner, private modes and file type. Its parent directory and path ancestors must remain under trusted control. Bound parameters carry user values. Version checks, edits, session invalidation and history writes share a transaction. History targets use opaque IDs or the fixed admin identifier. User-facing names enter the DOM through text and option APIs.
- The SCIM listener binds to loopback with TLS, requires its own bearer, rejects browser origins, checks framing and limits request size and depth. It scopes resource lookup, membership references and output to one organization. Provisioning cannot assign roles. Treat the provisioner as trusted for reactivation of previously assigned accounts. Clear assignments when access must stay removed.
- No new dependencies, dynamic code execution or shell interpolation were introduced into the reviewed runtime paths.

## Operating limits

At fcdd021 the SCIM launcher prints a fresh bearer to standard output. Use a private terminal with recording and log capture disabled. Restart the listener if the bearer is exposed. The adapter paginates output after reading a complete directory snapshot. Limit this configuration to a controlled local workload and monitor storage for retained history and closed sessions.

## Local evidence

Pytest also emitted the existing pytest-asyncio deprecation warning about the unset fixture loop scope.

~~~text
$ python -m pytest -o addopts= -q tests/test_studio_directory.py tests/test_studio_scim.py tests/test_directory_boundary.py
...................                                                      [100%]
19 passed in 2.04s
$ python tools/check_secrets.py --base $(git rev-parse 632d849)
Secret scan clean across 4 commit(s).
$ python -m pip check
No broken requirements found.
~~~

The working tree scan applied tools.check_secrets.has_secret to regular tracked and nonignored untracked files, excluding symlinks.

~~~text
working files 2395 matches 0
~~~

I ran pip-audit with `-r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` using a cache-only HTTP adapter and disabled network connections. All 24 pinned versions had cached PyPI records. The result covers the December 25 snapshot. Refresh advisory data before release. The existing version lock lacks artifact hashes, which accounts for the warning.

~~~text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 {'25 Dec 2026'}
~~~

## G5 recheck at ff8307e

**Sign-off confirmed for the same scope.** The launcher now rejects non-terminal standard output before constructing the provisioner or generating a bearer. This closes the redirection concern. Operators still need to ensure the terminal is private and unrecorded. Blank query values survive parsing for validation, so an empty filter is rejected instead of returning an unfiltered page. The same pytest-asyncio warning appeared.

~~~text
$ python -m pytest -o addopts= -q tests/test_studio_directory.py tests/test_studio_scim.py tests/test_directory_boundary.py
....................                                                     [100%]
20 passed in 2.06s
$ python tools/check_secrets.py --base $(git rev-parse fcdd021)
Secret scan clean across 1 commit(s).
~~~
