# Phase 22 • Verification and work history

Baseline f897239 on the development line. The [brief](../briefs/studio-lifecycle.md), [decision](../adr/240-studio-lifecycle.md) and [contracts](../plans/studio-lifecycle.md) constrain this work to an opt-in private pool. The [site record](studio-lifecycle-site.md) separates the earlier cross-host rehearsal from local verification of the final code.

## G0–G4 • Implementation and correction

Defined the tenant and roster boundary, isolated the new schema, and developed resident sessions, the authority and managed controls separately. Integrated CLI service and standby operation, then added explicit clean release and refusal of late renewal. Private site testing covered process death with one outstanding job. Final local coverage includes refusal of a stale reservation after a pause, contention and clock rollback.

The [code reviewer](../reviews/studio-lifecycle.md) found a recovery problem despite a passing suite. Two consecutive failures could send work back to the first worker and exhaust the attempt budget. The added regression reproduced it before the fix.

~~~text
E   AssertionError: assert ['east', 'north', 'east'] == ['east', 'north', 'west']
~~~

Commit 1ef30ec advances through available compatible workers on retry and spreads initial claims by sequence. Independent review verified completion on the third host. The [independent tests](studio-lifecycle-independent.md) include conflicting submissions, concurrent staging and ownership, retained decisions and process cleanup. The [security report](studio-lifecycle-security.md) records two reviewed low subprocess findings and the cached dependency advisory cutoff. The final type check initially rejected the fixture's inferred object type. Commit feb77e6 makes the expected three-host set explicit. Production code is unchanged since 1ef30ec.

## G5 • Scoped regression

Recreated the disposable PostgreSQL authority for the lifecycle runtime, authority, resident and control modules. Ran the broader Studio, directory, management and workflow checks. Black, isort, mypy and fatal Flake8 checks (E9, F63, F7, F82) covered ten changed Python files. Pytest warned about the unset default asyncio fixture loop scope.

~~~text
27 passed in 6.75s
403 passed in 20.27s
All done! ✨ 🍰 ✨
10 files would be left unchanged.
Success: no issues found in 10 source files
0
FORMAT_TYPES_FATAL_LINT_OK
~~~

Executed the [operator example](../studio-lifecycle.md) on a fresh database. The final three responses show worker drain, completion and credential staging.

~~~text
{"active": 0, "restarts": 0, "starts": 1}
{"done": 1, "epoch": 1, "events": [], "failed": 0, "generation": 1, "live": false, "paused": false, "pending": null, "queued": 0, "revoked": false, "running": 0, "staged": false, "version": 0}
{"done": 1, "epoch": 1, "events": [{"action": "stage", "at": 1798403051338, "version": 1}], "failed": 0, "generation": 1, "live": false, "paused": false, "pending": null, "queued": 0, "revoked": false, "running": 0, "staged": true, "version": 1}
~~~

## G5 • Playwright

Ran management-studio, studio-identity and studio-directory (standalone, shared and native) in Chromium. The native run used separate managed accounts and live PostgreSQL data. Injected empty and expired display states and a 503 for confirmation failure. Refresh verified unchanged state. Exercised keyboard confirmation, busy-state completion and focus, reduced motion, light and dark at 1440, 1280 and 390 pixels, and 200% CSS zoom at 1280. Inspected captured layouts including the narrow reviewer and zoomed controls. This does not establish assistive technology conformance.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
~~~

## G5 • Full regression

The initial post-fix archive at 1ef30ec ran with Python 3.12, temporary PostgreSQL 17 on a private socket, loopback NATS and the harness drill enabled. Also ran the serialization and broker configuration modules under the complementary dependency environment. These counts overlap. Two transport cases require a security capability the tested transports do not advertise.

~~~text
6148 passed, 7 skipped, 5 subtests passed in 334.21s (0:05:34)
51 passed in 0.28s
~~~

Final archive 869b69a from git archive with the same isolated services and harness settings. Executed python -m pytest -q -o addopts= -rs with JUnit output. The temporary services stopped after the run.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6148 passed, 7 skipped, 5 subtests passed in 331.98s (0:05:31)
~~~
