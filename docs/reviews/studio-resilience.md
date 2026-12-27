# G4 code review • Studio resilience

Code Reviewer · 26 December 2026 · **Pass for local synthetic verification**

Reviewed `e90ffb1..97fe36a` and the revised native test (Git blob `883b0bdfcd67f4319faf06cc332e4735f33cf45c`) against the [brief](../briefs/studio-resilience.md), [contracts](../plans/studio-resilience.md) and [verification matrix](../plans/studio-resilience-verification.md).

## Findings

| Severity | Location | Finding and resolution |
| --- | --- | --- |
| MINOR | tests/test_studio_native.py, test_native_audit_beyond_serialized_limit | The large fixture originally exercised only an organization edit and the audit window. The builder added assignment approval, a touched session check and rejection after revocation from a second connection. Reviewed the revised test and reran it successfully. |

No open blockers or major findings. The shared policy engine still validates commands and requires another administrator for grants. The native adapter binds parameters and serializes changes on the tenant state row. Bound administrator checks share that transaction with the edit. A separate server-side restriction limits emergency actions even if the browser controls are bypassed. The recovery path compares the audit witness before clearing access under the same lock.

The archive authenticates the ordered audit stream. Operators still need independent backup integrity checks for other relations, a trusted database and service host, and a current witness in separate custody. The drill uses disposable local nodes. Physical fencing across hosts and production readiness remain outside this verdict. Release documentation and changelog were still in progress during review.

## Independent local evidence

Commands and stdout follow. Pytest also emitted a deprecation warning on stderr for an unset asyncio fixture loop scope.

~~~text
$ python -m pytest -q -o addopts= tests/test_studio_{native,custody,evidence,resilience}.py
..........                                                               [100%]
10 passed in 5.78s
$ python -m tools.studio_resilience_drill
refused AUTHORIZATION_CONSUMED
Writer fenced. WAL, receipt, history and session revocation verified after promotion.
Cold copy verified. Retired alias absent. Administrators, grants, sessions and proposals cleared.
$ node apps/maple-web/tests/studio-directory.mjs --native
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
$ python -m pytest -q -o addopts= tests/test_studio_native.py
...                                                                      [100%]
3 passed in 1.24s
~~~

A separate disposable-cluster probe seeded 200,000 audit rows before running the drill's `_prepare` fixture. It checked the remaining live session with idle renewal, checked the revoked session, archived the history and applied `reset_recovery` before rechecking the previously live session.

~~~text
audit bytes 18620416
audit window 200 live author
revoked Session unavailable
after reset Session unavailable
~~~
