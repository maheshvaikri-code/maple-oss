# G5 security review of persistent agent pools

**Pass for local use at 158820b.** Reviewed 7e64483..1861e8a against
[P1–P4](../briefs/agent-pools.md), then verified the startup fix. No
remaining security veto. This review grants no deployment or trial approval.

## Finding and verification

**High, resolved (P1).** At 1861e8a the first executor thread could claim
work before a later thread failed to start. A failed startup could therefore
have executed a handler. The regression test added during review produced

```text
FAILED tests/durable/test_pool.py::test_failed_thread_start_never_claims - as...
========================= 1 failed, 22 passed in 2.44s =========================
```

At 158820b the supervisor opens the readiness gate after all submissions
succeed. On failure it signals stop before releasing the waiting workers.
Local Python 3.12, `python -B -m pytest -o addopts='' -p no:cacheprovider -q tests/durable/test_pool.py`

```text
.......................                                                  [100%]
23 passed in 0.33s
```

## Trust boundaries and residual risks

- The assets are task ownership, handler effects and database credentials.
  Pool size, idle interval and worker prefix are bounded. The worker checks
  leases, handler names and callability. The pool adds no SQL, shell, file
  path, payload logging or dynamic code evaluation.
- Registration and task operations retain the existing database identity and
  ownership checks. All handlers in a process must be trusted together and
  thread-safe. The 32-slot cap applies per invocation. A supervisor must
  enforce aggregate resource limits and deadlines because a blocked handler
  can delay drain indefinitely. Reconcile ambiguous commits before restart.
- The [trial plan](../plans/pool-site.md) requires verified private artifacts,
  distinct roles, verified TLS, limited synthetic work, independent fencing
  and a separate promotion decision. Live dispatch and wheel installation
  belong to QA. No remote activity or host qualification was performed.

## Offline security checks

A pattern scan for cloud keys, GitHub and API tokens, private key headers
and credentials in URLs found zero matches in the outgoing patches through
158820b. The tracked tree matched only two example.test fixtures and an
example key in a leak-detection test. Manual review found no new secret.

No dependency change. Local `python -B -m pip check` and pip-audit's
PyPIService against cached PyPI responses for the installed PostgreSQL
driver and its dependencies produced the following output. The final column
counts known advisories. This check used only the local snapshot, with no
network fallback or refresh.

```text
No broken requirements found.
pg8000 1.31.8 0
asn1crypto 1.5.1 0
python-dateutil 4.0.0 0
scramp 1.5.0 0
```
