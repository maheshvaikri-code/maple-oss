# Studio 27 verification

Local macOS · 27 December 2026 · [Code review](../reviews/studio-27.md) · [Security](studio-27-security.md) · [Independent QA](studio-27-independent.md)

The Python run used Python 3.12 with PostgreSQL 17 on a new private Unix socket and loopback NATS. Enabled MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL with `python -m pytest -o addopts= -q -rs`. The full run included the integrated Python changes. Later fixes affected client layout, keyboard focus and repeat selection only. Pytest emitted a deprecation warning about the default asyncio fixture loop scope. Coverage collection was disabled for this run.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6258 passed, 7 skipped, 5 subtests passed in 375.12s (0:06:15)
~~~

## Local checks

Black, isort, Flake8 E9/F63/F7/F82 and mypy on nine changed Python files. Node module syntax checks and the relative link check of 578 targets passed. The review reports distinguish cached audit results from current external advisory coverage.

~~~text
All done! ✨ 🍰 ✨
9 files would be left unchanged.
0
Success: no issues found in 9 source files
README has all 5 required sections
26 design references verified
~~~

## Chromium

The browser matrix covers management, Workbench, evidence, identity and three directory profiles. Evidence exercises the synthetic lab with four cases across two registered workers. It verifies that a deliberate evaluation mismatch still has completed workflow history, checks that duplicate frames are suppressed, and rejects tenant, workspace and action overrides. The visual editor check includes keyboard ordering, stale validation, retry and exported JSON. Tested light and dark, reduced motion, 1280/1440 and 390 CSS pixels and 200% CSS zoom for evidence views. Builder also ran at 360 pixels. CSS zoom is a reflow check. Native zoom and assistive technology were not verified.

The first selection focus, active-tool visibility and draft persistence assertions each reproduced a defect. The final run follows those corrections. Reused the adjacent checkout's Playwright installation using a temporary symlink. No remote hosts or providers participated.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
~~~

All seven browser invocations exited successfully at 1e80913. Temporary dependency link removed. Local integration excludes the separate README logo edit and assets directory. No push or release.
