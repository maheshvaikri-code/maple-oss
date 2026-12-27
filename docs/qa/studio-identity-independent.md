# G5 independent QA · Studio identity

**QA verdict · PASS** for the Studio scope in the [brief](../briefs/studio-identity.md) and [plan](../plans/studio-identity.md). Tested 8b31e32..a50d657 and repeated both browser suites and the targeted Python suite on 1b5499e after the Retry-After change. Security sign-off is separate.

## Acceptance evidence

| Criterion | Executed checks | Result |
| --- | --- | --- |
| 1. Authentication modes | Original key lab and identity browser suite. Local login required both factors. Signed OIDC claims with missing MFA, incorrect subject, nonce, audience or key failed. Enterprise screens hid the key field. | Pass |
| 2. Binding and role enforcement | Rejected changed role, operator, workspace and tenant, permissive files and linked files. Exercised separate author and reviewer sessions through PostgreSQL approval and observed policy v2. | Pass |
| 3. Lifetime and replay | Concurrent TOTP and OIDC reuse, clock rollback, five attempts then HTTP 429 with Retry-After 60, background reads, token replacement and logout. Chrome cleared an open dialog on simulated check denial. | Pass |
| 4. Local integration | Disposable PostgreSQL, Chrome and loopback HTTPS issuer with signed tokens and PKCE. Browser checks covered keyboard, light/dark themes, zoom, narrow screens, origin and storage. | Pass |

## Regression output

Python 3.12.16 and Node v24.24.0 with the plan's local PATH and PYTHONPATH. The pytest-asyncio fixture loop scope deprecation warning appeared on both runs. No flaky results observed. This was a targeted run.

~~~text
$ python -m pytest -o addopts= -q tests/test*studio*.py tests/test_gate_workflows.py
64 passed in 4.10s
~~~

On 1b5499e the commands returned the following output.

~~~text
$ python -m pytest -o addopts= -q tests/test*studio*.py tests/test_gate_workflows.py
64 passed in 3.76s
$ node apps/maple-web/tests/studio-identity.mjs
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
$ node apps/maple-web/tests/management-studio.mjs
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
~~~

## Independent boundary checks

Using the loopback fixture with mocked data, logged in twice with successive synthetic TOTP periods. Checked old and replacement credentials, then called decide as author and propose as reviewer. Both disallowed actions returned 403.

~~~text
author old, new, forbidden action: [403, 200, 403]
reviewer old, new, forbidden action: [403, 200, 403]
~~~

With a frozen monotonic clock, checked validity one second before, at and one second after each deadline. The initial idle probe accidentally touched the session at 600 seconds and returned three valid results. The corrected probe used no activity for idle expiry and touches every 600 seconds for absolute expiry. Enrollment rows give username length, password length and acceptance.

~~~text
900 [True, False, False]
28800 [True, False, False]
127 12 True
128 256 True
129 12 False
128 257 False
128 11 False
~~~

No product defects found in these checks. Browser expiry used an injected 403 while server expiry used controlled time. No live provider or production service was involved.
