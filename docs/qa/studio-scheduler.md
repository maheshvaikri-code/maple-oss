# Phase 21 • Verification and work history

Baseline eb82941. Final runtime 3136005 on feat/studio-distributed-scheduler. [Independent QA](studio-scheduler-independent.md), [security review](studio-scheduler-security.md), [code review](../reviews/studio-scheduler.md) and [physical handoff](studio-scheduler-site.md) cover the separate gates.

## Build history

G0–G2 froze the [contracts](../plans/studio-scheduler.md). Three packages delivered the PostgreSQL authority, correlated worker channels and Studio controls. The integrating engineer repeated the six PostgreSQL checks and shut down the disposable cluster after ending the database worker session. The initial integration tests failed on the missing runner and the original HTTP role map. After integration, 55 focused tests passed.

The first archive passed the suite, but independent review reproduced a standby accepting a remote batch as local. The new regression initially lacked a binding operation. The fix stores the execution binding on first lease acquisition and compares it before controller operations. Mismatched configuration now exits with code 2 without moving the reservation. The final focused test includes missing transport, changed port and changed key. Separate QA verified that resume after a paused run waits for lease expiry and needs a fresh run command.

~~~text
6125 passed, 7 skipped, 5 subtests passed in 325.82s (0:05:25)
56 passed in 3.98s
~~~

## AC1 • Synchronous recovery and durable workflow

Ran python -m tools.studio_scheduler_drill with private PostgreSQL 17 data directories. The drill checked synchronous replication and replay, old writer shutdown, receipt idempotence, the control version, saved wave and exact attempts 2, 1, 1. It used a MAPLE DurableWorker after local promotion and verified rejection of the former lease.

~~~text
Synchronous standby replayed the schedule and workflow receipt
Old writer offline, old controller fenced, receipt preserved
{'done': 3, 'failed': 0, 'queued': 0, 'running': 0, 'revision': 5, 'quarantined': 1}
~~~

## AC2–3 • Authentication, execution and worker loss

Temporary loopback SSH accounts used the local OS login with isolated test keys, disabled forwarding, no passwords and a forced fixed program. The first fixture under /tmp was refused by OpenSSH ownership checks. Relocated it to a private directory under the user home without weakening checks. Verified public-key acceptance and refusal with the wrong host pin. A macOS BSM audit session warning occurred during the local server test. This was not a host audit qualification. Shut down the listeners and removed their temporary keys.

CLI install, authenticated run, status and standby on the same batch at 3136005, followed by a two-listener failure drill. The second exercise used separate keys, the real SSH launcher, a one-reply east responder and a persistent west responder. See the site report for separate physical evidence.

~~~text
incorrect host key rejected
install 0 {"done": 0, "failed": 0, "paused": false, "pending": null, "quarantined": 0, "queued": 0, "revision": 0, "running": 0, "version": 0}
run 0 {"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 4, "running": 0}
status 0 {"done": 3, "failed": 0, "paused": false, "pending": null, "quarantined": 0, "queued": 0, "revision": 4, "running": 0, "version": 0}
standby 0 {"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 4, "running": 0}
install 0 {"done": 0, "failed": 0, "paused": false, "pending": null, "quarantined": 0, "queued": 0, "revision": 0, "running": 0, "version": 0}
run 0 {"done": 12, "failed": 0, "quarantined": 1, "queued": 0, "revision": 12, "running": 0}
status 0 {"done": 12, "failed": 0, "paused": false, "pending": null, "quarantined": 1, "queued": 0, "revision": 12, "running": 0, "version": 0}
verified two distinct pinned sessions, east exited after one reply, attempts [1, 1, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1]
both listeners and database stopped, temporary keys removed
~~~

## AC4 • Managed Studio

Verified 26 pinned references with python -m tools.design_references. Ran the management, identity and directory Playwright programs with shared and native variants. Inspected scheduler captures for desktop light and dark themes, mobile review controls and 200% reflow. Tested two managed accounts, reject, pause, resume, keyboard confirmation and revocation. Human screen-reader testing remains open.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
~~~

## AC5 • Regression

The documented local batch example ran against a disposable database. Black, isort, mypy with explicit package bases and silent imported modules, and flake8 E9/F63/F7/F82 ran on 14 changed Python files. Bandit reported two low subprocess warnings and one medium temporary-directory warning. The security review explains the three findings. No rule was suppressed.

Ran targeted Studio, directory and gate tests, then verified a clean archive with python -m pytest -q -o addopts= -rs, private PostgreSQL, loopback NATS and harness drills. The alternate environment covers the serialization and NATS-driver conditions with 51 overlapping tests. The two excluded transport capabilities remain outside coverage. Pytest also emitted the existing asyncio fixture-scope deprecation warning.

~~~text
{"done": 0, "failed": 0, "paused": false, "pending": null, "quarantined": 0, "queued": 0, "revision": 0, "running": 0, "version": 0}
{"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 4, "running": 0}
{"done": 3, "failed": 0, "paused": false, "pending": null, "quarantined": 0, "queued": 0, "revision": 4, "running": 0, "version": 0}
All done! ✨ 🍰 ✨
14 files would be left unchanged.
Success: no issues found in 14 source files
0
FORMAT_TYPES_FATAL_LINT_OK
394 passed in 19.61s
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6126 passed, 7 skipped, 5 subtests passed in 320.96s (0:05:20)
51 passed in 0.27s
~~~
