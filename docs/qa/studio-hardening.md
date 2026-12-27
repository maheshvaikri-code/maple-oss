# Phase 15 • Local verification

Runtime e963db7 and guide c322963 on feat/studio-hardening. Synthetic records only. See [code review](../reviews/studio-hardening.md), [independent QA](studio-hardening-independent.md) and [security and privacy](studio-hardening-security.md). The following runs overlap. Do not sum their counts.

## Repeatable checks

Python 3.12, Chrome, PostgreSQL 17 and the existing project dependencies. The browser tests create and stop disposable services. They do not use a partner tenant or a remote site.

~~~sh
python -m pytest -q -o addopts= tests/test_studio_*.py tests/test_directory_boundary.py tests/test_management_studio.py tests/test_gate_workflows.py
node apps/maple-web/tests/management-studio.mjs
node apps/maple-web/tests/studio-identity.mjs
node apps/maple-web/tests/studio-directory.mjs
node apps/maple-web/tests/studio-directory.mjs --shared
~~~

The final static checks covered Black, isort, strict mypy on the eleven changed Python files, CI flake8 selection and Bandit on the edited tools. The shared browser walk uses real PostgreSQL and the test issuer. It exercises approval by keyboard, denial of requester controls, preservation of repeated spaces, 200% CSS zoom and managed OIDC suspension. The existing fixture loop scope warning remains.

~~~text
96 passed in 6.75s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
All done! ✨ 🍰 ✨
11 files would be left unchanged.
Success: no issues found in 11 source files
0
CHECKS_OK
~~~

Reviewed the [requester view](studio-pending.png), [approval confirmation](studio-confirm.png), narrow layout and dark zoom view. The Users page ran at 1440, 1280, 390 and 1280 with 2× CSS zoom in both themes. The automated walk does not establish a full assistive technology matrix.

## Additional temporary probes

Ran the actual CLI under a pseudo-terminal with disposable MFA material. Separate administrator, approver, provisioning and operator servers used a private socket. The recovery probe used a separate destination database within the isolated cluster. The original was disposable and the destination never served requests. A second probe used PostgreSQL TLS and SCRAM on loopback. No site deployment or cross-host failover was exercised.

~~~text
Directory initialized. Admin enrolled via PTY with protected profile.
TLS SCIM created a user and group. No implicit access.
Two MFA server processes. Self approval denied. Independent decision granted access.
Operator CLI read four PostgreSQL registrations. SCIM suspend and reactivate left the old session denied. No active sessions.
Removed users, teams and sessions (0, 0, 0)
CLI backup, witness verification, isolated recovery and retention passed. No grants or sessions restored.
Loopback PostgreSQL 17 TLS and SCRAM. Independent grant verified. 8/8 readers denied after revocation.
Unrelated CA and mismatched service password rejected.
~~~

The CLI example had no records old enough to prune. The committed tests advance the clock, verify the cutoff and inspect backup bytes before and after retirement.

## Capacity sample

The loopback socket trial created 1,000 users sequentially through the provisioning actor, populated one team and granted the first account access via two administrators. Measured individual read latencies with perf_counter and inclusive quantiles while regression tests also ran. Eight threads checked authorization before and after a synchronized revocation. These samples do not measure WAN latency, sustained write load or an availability objective.

~~~text
1000 synthetic accounts, 1000-member team, 200 visible audit events, 231903 JSON bytes
Session check 100 reads, median 3.72 ms, p95 4.70 ms
Admin snapshot 50 reads, median 5.45 ms, p95 6.35 ms
SCIM page 50 reads, median 5.60 ms, p95 6.52 ms
8/8 concurrent readers denied after committed revocation.
~~~

## Applications

Ran tools/check_applications.sh in an isolated c322963 archive with offline npm cache and the existing installed Bot development environment.

~~~text
96 passed in 3.81s
applications: 96 distinct passing tests
ℹ pass 105
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
Designer browser walk passed
~~~

## Repository regression

Clean git archives, each with a private PostgreSQL 17 socket and loopback NATS server, harness drill enabled. Ran python -m pytest -q -o addopts= -rs with a JUnit report. First run on 67607d5 before the static statement and review fixes.

~~~text
5815 passed, 7 skipped, 5 subtests passed in 305.12s (0:05:05)
~~~

Final clean archive on c322963 with all review fixes.

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5815 passed, 7 skipped, 5 subtests passed in 308.48s (0:05:08)
~~~
