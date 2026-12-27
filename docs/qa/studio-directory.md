# Phase 14 • Studio directory qualification

The runtime candidate is ff8307e on feat/studio-directory. All identities were synthetic. Tests used local services. The [operator guide](../studio-directory.md) includes the lab and two reviewed screenshots. See [code review](../reviews/studio-directory.md), [independent QA](studio-directory-independent.md), [security](studio-directory-security.md) and [privacy](studio-directory-privacy.md).

## Runtime candidate

Ran the following tests with Python 3.12 and local Chromium. The browser walks used real local Studio endpoints. Visual review covered light and dark themes, 1280 and 1440 desktop widths, narrow reflow and CSS zoom. This does not certify assistive technology support or other browsers.

~~~sh
python -m pytest -q -o addopts= tests/test_directory_boundary.py tests/test_management_studio.py tests/test_studio_*.py tests/test_gate_workflows.py
~~~

Separate temporary probes used a private terminal, TLS client and separate administrator, provisioning and operator processes. The capacity probe used one host and measured reads with synthetic data. These figures provide a development baseline only. The concurrency probe started reads after the revocation committed. No long soak or multi-host consistency claim.

~~~text
84 passed in 6.04s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Directory initialized. Admin enrolled via PTY with protected profile.
TLS SCIM created a user and group. No implicit access.
Operator CLI read four PostgreSQL registrations. SCIM suspend and reactivate left the old session denied. No active sessions.
1000 synthetic accounts, 1000-member team, 200 visible audit events, 231851 JSON bytes
Session check 100 reads, median 0.08 ms, p95 0.09 ms
Admin snapshot 50 reads, median 1.06 ms, p95 1.18 ms
SCIM page 50 reads, median 1.22 ms, p95 1.44 ms
8/8 concurrent readers denied after committed revocation.
All 235 files have proper license headers
All done! ✨ 🍰 ✨
235 files would be left unchanged.
0
Success: no issues found in 235 source files
CHECKS_OK
~~~

## Additional checks on fcdd021

These runs preceded the SCIM blank query and terminal fixes. Counts overlap with the full test suite. In order, the excerpts cover durability, governance, gates, applications, web, Designer, web integration and connected Bot.

~~~text
987 passed in 44.83s
85 passed in 0.85s
governance: 85 distinct passing tests
56 passed in 7.74s
96 passed in 4.42s
applications: 96 distinct passing tests
ℹ pass 105
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
Designer browser walk passed
Ran 94 tests in 1.644s
OK
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

## Full regression on ff8307e

Clean archive with private PostgreSQL 17 and NATS.

~~~text
.......................................................                  [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5803 passed, 7 skipped, 5 subtests passed in 302.43s (0:05:02)
~~~
