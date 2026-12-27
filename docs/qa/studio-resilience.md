# Phase 16 • Verification history

Native runtime 97fe36a. Additional assertions at 2867984 cover the workflow and an authorized session, renewal and denial beyond the previous storage limit. The runtime stayed unchanged. See [independent QA](studio-resilience-independent.md), [code review](../reviews/studio-resilience.md), [security and privacy](studio-resilience-security.md) and [the monitored KVM trial](studio-resilience-site.md).

## Local regression and browser matrix

Used Python 3.12, PostgreSQL 17, the repository's Playwright installation and local Chrome. Real loopback services and synthetic identities. The focused suite includes overlapping cases with the full run. A pytest-asyncio warning about the unset fixture loop scope remains.

~~~sh
python -m pytest -q -o addopts= tests/test_studio_*.py tests/test_directory_boundary.py tests/test_management_studio.py tests/test_gate_workflows.py
node apps/maple-web/tests/management-studio.mjs
node apps/maple-web/tests/studio-identity.mjs
node apps/maple-web/tests/studio-directory.mjs
node apps/maple-web/tests/studio-directory.mjs --shared
node apps/maple-web/tests/studio-directory.mjs --native
python -m tools.studio_resilience_drill
~~~

~~~text
106 passed in 14.42s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
refused AUTHORIZATION_CONSUMED
Writer fenced. WAL, receipt, history and session revocation verified after promotion.
Cold copy verified. Retired alias absent. Administrators, grants, sessions and proposals cleared.
~~~

Reviewed the [light desktop](studio-emergency.png), [dark mobile](studio-emergency-mobile.png) and zoom captures. Tested the responder at 1440, 1280, 390 and 1280 with 2× CSS zoom in both themes with reduced motion. Keyboard confirmation suspended the user and another profile saw the audit entry. The first mobile screenshot repeated a bottom tile on the Mac. The browser test now adjusts the capture window before taking the screenshot. This is a Chrome test, with assistive technology qualification still open.

## Maintenance trial

A temporary pseudo-terminal probe started separate administration, provisioning and operator processes. A first attempt rotated the application key with the operator still running. Authorization was rejected as intended, but the harness required a clean shutdown without diagnostic output and failed that assertion. The final run stopped the operator before rotation while leaving the administrator running to demonstrate stale generation denial. The source and destination for failover were disposable servers on the same Mac.

~~~text
Directory initialized. Admin enrolled via PTY with protected profile.
TLS SCIM created a user and group. No implicit access.
Two MFA server processes. Self approval denied. Independent decision granted access.
Operator CLI read four PostgreSQL registrations. SCIM suspend and reactivate left the old session denied. No active sessions.
Revoked administrator and previous key generation rejected on live sessions. Offline archive verified after rotation.
~~~

## Static analysis

Black, isort, mypy, CI flake8 selection and Bandit on the edited tools. The first Bandit check flagged the fixed temporary path. The drill now checks path safety and length with the platform temporary directory. PyYAML had no installed typing stubs for the workflow test. Used mypy with --explicit-package-bases --follow-imports=silent --follow-untyped-imports to analyze installed source. No new dependencies.

~~~text
All done! ✨ 🍰 ✨
13 files would be left unchanged.
Success: no issues found in 13 source files
0
CHECKS_OK
~~~

## Full suite

Clean archive of 97fe36a with private PostgreSQL 17, NATS and the harness drill enabled. The additional test assertions at 2867984 passed in the subsequent focused run above. No runtime changes followed.

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5825 passed, 7 skipped, 5 subtests passed in 311.96s (0:05:11)
~~~
