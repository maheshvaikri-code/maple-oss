# Distributed Studio qualification • 27 December 2026

Candidate c7fb33f. [Independent QA](studio-distributed-independent.md), [security and privacy](studio-distributed-security.md), [code review](../reviews/studio-distributed.md), [site exercise](studio-distributed-site.md) and [withdrawal](../releases/studio-distributed.md) cover separate checks.

## Work history

- d3987a4 and a679c84 recorded boundaries and acceptance. 1c76a06 implemented the collector schedule and stream contract. eb20ab2 recorded the three-host client exercise and offline replay.
- aa41cb2 added private snapshot recovery. 71fafa8 added durable delivery. 24e2c5e integrated the five commands, loopback receivers, Studio and native lab. An early process test expected two alerts from a rule requiring two errors while the lab had one. The test now uses the documented lab thresholds and verifies both codes.
- Independent review reproduced clock inversions under queue contention, old approval reuse after recovery and elevated collector roles. 15954dd changed live timestamp acquisition and journal binding. c7fb33f selected dedicated credentials and enforced reporting restrictions. The reviewers repeated the checks.

## Integrated process exercise

Used a disposable PostgreSQL cluster, one private Observe ledger and a temporary directory with two local MFA profiles. Separate collector and receiver processes populated the journal before any browser session. A private TLS sink returned 400 then 204. A managed author connected in background-report mode, requested retry and attempted self approval. The reviewer logged in after the author process exited and decided once. The second decision returned 400. A fresh dispatcher used the same queue and certificate. It received 204 and then found no more work. The receiver compared the full original event and Idempotency-Key. Captured output follows.

~~~text
Two unattended frames accepted before any Studio login.
HTTPS rejected first event permanently, accepted second.
Author requested retry. Self approval blocked.
Independent reviewer approved after process restart. Replay blocked.
Restarted dispatcher delivered exact original with unchanged ID, then idle.
~~~

Private HTTPS tests also exercised chat, temporary refusal, redirects and an unrelated CA. Recovery tests exercised wrong witnesses, scope, concurrent backup, loss of the original, no overwrite and cleared authority. The [browser lab](studio-distributed.png) uses an in-process refusal fixture independent of the TLS exercise. [Reviewer mobile](studio-distributed-mobile.png) and [confirmation at 2× CSS zoom](studio-distributed-confirm.png) were inspected. The extra keyboard probe used reduced motion, Escape and focus restoration. CSS zoom is a reflow proxy. No screen reader certification was attempted.

## Static and targeted checks

Black, isort, mypy with explicit package bases and fatal Flake8 checks on changed Python sources. Bandit on changed tools. Studio, management transport, directory boundary and gate workflow pytest tests, followed by the management-studio, studio-identity and studio-directory Playwright programs including shared and native directory modes. Parent commands exited zero.

~~~text
All done! ✨ 🍰 ✨
14 files would be left unchanged.
Success: no issues found in 14 source files
0
CHECKS_OK
259 passed in 19.83s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Retry dialog and focus passed light 1440 1
Retry dialog and focus passed light 1280 1
Retry dialog and focus passed light 1280 2
Retry dialog and focus passed light 390 1
Retry dialog and focus passed dark 1440 1
Retry dialog and focus passed dark 1280 1
Retry dialog and focus passed dark 1280 2
Retry dialog and focus passed dark 390 1
~~~

## Clean archive regression

Each archive had a separate private PostgreSQL socket and NATS server. MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL were enabled. Used `python -m pytest -q -o addopts= -rs --junitxml="$T/reg.xml" --tb=short`. The existing pytest-asyncio fixture loop deprecation warning remains. Both runs exited zero. Counts overlap.

~~~text
24e2c5e
5976 passed, 7 skipped, 5 subtests passed in 313.21s (0:05:13)
c7fb33f
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5978 passed, 7 skipped, 5 subtests passed in 318.62s (0:05:18)
~~~

An alternate Python 3.12 installation with protobuf and without the NATS driver exercised the five corresponding conditions separately. The two policy enforcement tests do not apply to transports without that capability.

~~~text
python -m pytest -q -rs -o addopts= tests/core/test_serialization.py tests/broker/test_broker_config_fidelity.py
51 passed in 0.27s
~~~
