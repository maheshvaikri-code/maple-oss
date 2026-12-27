# Enterprise 24 merge security review

**PASS for source integration** of `c6c73cf..f42fb44`. Independent G5 Security Reviewer, 2026-12-27. No blockers against the [recovery](../briefs/studio-recovery.md) and [multi-site](../briefs/studio-multisite.md) briefs.

- Trusted POSIX supervisor and synthetic workload only. The receiver checks an independently supplied digest before parsing bounded archive bytes, validates paths and creates private outputs exclusively. The builder buffers trusted Git output before the size check. Keep the checkout, interpreter, PATH and parent directories trusted.
- Fixed commands use argument vectors. Gateway credentials travel over private stdin. Arithmetic workers receive fixed code and pipes with resource limits, but share the host account. SQL binds values or selects literal table names. The history read uses a server-derived timeline and a length cap.
- Exclusive witness creation and sync precede side effects. Uncertain completion consumes the claim. Fencing, replay, state parity, timeline and stale settlement checks depend on frozen writes and supervised endpoints. The local simulation supplies its own approval. Physical sites require independent authorization, endpoint binding, persistent witness and restart fencing. This review excludes external harnesses, deployment and production availability.

## Local evidence

Ran `python -B tools/check_secrets.py --base "$(git rev-parse c6c73cf)"` at clean HEAD `f42fb44`, `python -B -m pip check` and `python -B -m pytest -q -o addopts= -p no:cacheprovider tests/test_studio_{artifact,handoff}.py tests/test_recovery_gateway.py` with the sibling maple-oss environment. Pytest warned about unset asyncio fixture loop scope.

~~~text
Secret scan clean across 22 commit(s).
No broken requirements found.
...........................................                              [100%]
43 passed in 0.95s
~~~

No dependencies changed. Independently matched all 24 durable CI lock pins by normalized name and version to cached pip-audit PyPI responses dated 25 December 2026. No non-withdrawn advisory IDs appeared. Sample output and matched count with missing names follow. Refresh advisories before release. No network or database tests in this review.

~~~text
pg8000 Fri, 25 Dec 2026 02:33:03 GMT []
cryptography Fri, 25 Dec 2026 02:33:02 GMT []
24 set()
~~~
