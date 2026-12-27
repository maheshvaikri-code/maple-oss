# G5 security review of Studio recovery

[ROLE: Security Reviewer] · Class L · 2026-12-27 · enterprise and startup enabled

**Pass for the trusted, synthetic POSIX lab.** Reviewed `c6c73cf..53c0470` against the [brief](../briefs/studio-recovery.md), [ADR 241](../adr/241-studio-recovery.md) and [operator guide](../studio-recovery.md). No blocking findings. This verdict excludes remote harnesses, site qualification, tenant confinement and production failover.

## Trust boundaries

- **Artifact integrity.** The receiver must trust its verifier, output parent and independently delivered digest and revision. The verifier hashes a bounded in-memory snapshot before parsing those same bytes. It rejects links, unsafe paths, case collisions and unsupported member types. Extraction creates a private root and uses exclusive file creation. A Git comment alone gives no authenticity. The trusted builder buffers Git output before checking the 64 MiB limit, so reserve memory for the committed tree.
- **Worker authority.** The trusted supervisor sends the gateway capability via private stdin. The worker gets fixed Python source, an empty launch environment, closed extra descriptors, restricted resources and a bounded arithmetic protocol. It receives no database token. Its account still has access to local resources including the private PostgreSQL socket under local trust authentication. Keep arbitrary programs and untrusted users out of this account. The gateway configuration and optional worker factory must remain supervisor-controlled.
- **Recovery.** The authority checks the lease and reservation before dispatch. The drill probes obsolete settlement after replacement. Repeating pure work is intentional. Under a quiescent supervisor, promotion requires synchronous replication, replay and five-table equality, confirmed shutdown, socket loss and directory retirement. A failed attempt consumes the promotion opportunity. The local directory move depends on exclusive control of this machine. Snapshots include credential digests and stay in memory. The summary prints operational counts and timing.

## Evidence

Ran `python -B -m pytest -q -o addopts='' -p no:cacheprovider tests/test_studio_artifact.py tests/test_recovery_gateway.py` and the same invocation with `MAPLE_TEST_POSTGRES=1` and `tests/durable/test_studio_replica.py` on disposable clusters. Both runs warned about the unset asyncio fixture loop scope.

~~~text
.................                                                        [100%]
17 passed in 0.95s
....                                                                     [100%]
4 passed in 6.70s
~~~

Gitleaks was unavailable. A targeted pattern scan for private key headers, AWS, GitHub and API tokens and PostgreSQL credentials on `git log -p c6c73cf..53c0470` additions returned `0`. The tracked tree matched two test assertions and a synthetic AWS example. No credential identified.

Ran `bandit -q $(git diff --name-only c6c73cf..53c0470 -- 'tools/*.py')`. Findings reviewed without suppression.

~~~text
        Low: 8
        Medium: 2
        High: 0
Files skipped (0):
~~~

B608 at `_studio_replica.py:28` uses only five literal table names. B108 at line 104 uses atomic private directory creation under the system temporary directory. All eight B404 and B603 warnings concern subprocess imports and argument vectors for fixed interpreters, the existing resident command path and Git with validated hexadecimal revisions. Keep PATH and the checkout trusted. No job value becomes shell source.

Ran `python -m pip check` and `pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off`. The default audit attempted a blocked refresh. Repeated with network access still blocked and CacheControl reading existing responses directly. The unchanged lock adds no dependencies. Refresh advisory coverage before release and track hash pinning separately.

~~~text
No broken requirements found.
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 ['Fri, 25 Dec 2026']
~~~
