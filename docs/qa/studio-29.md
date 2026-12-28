# Studio 29 · Local qualification

27 December 2026, macOS arm64. [Code review](../reviews/studio-29.md) · [Independent QA](studio-29-independent.md) · [Security review](studio-29-security.md)

## Work history

The run started from 539a171. Three work packages covered read-only incident reporting, rolling Observe history and extension declarations. The parent integrated the workbench and disposable human review queue. All production controls stayed off.

The first integrated Studio run passed 526 tests. The first repository run passed 6,301 tests with seven skips. Independent review reproduced admission of a valid hybrid graph that neither editor can create. Before the fix, regression tests for a hybrid, one route and a repeated destination all failed. Checking the complete topology closed that gap. QA also found the editor and runtime disagreed about the maximum fork width. The final editor blocks a ninth parallel branch, keeps existing conditional drafts intact and explains how to proceed.

The user requested extra status colors. The final interface uses green, yellow, blue, red and neutral labels, with the red-orange brand accent reserved for main actions and selection. Browser tests assert actual label, distinct foreground and minimum foreground-to-background contrast on rendered run states. Both themes, 1440 and 1280 pixel layouts, 360 pixel reflow, reduced motion, keyboard and 200% CSS zoom were exercised. See [run labels](studio-29-status.png), [incident queue](studio-29-incidents.png) and [cost trends](studio-29-trends.png).

## Clean checkout

Final runtime and test revision 1d9276a, disposable private PostgreSQL and loopback NATS. The browser used the repository's existing Playwright dependency set. Separate Studio and repository counts overlap. Coverage collection was disabled. Pytest warned about the default asyncio fixture loop scope.

~~~text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q -rs tests/test_*studio*.py
530 passed in 35.16s
~~~

## Browser evidence

The nine local Chrome profiles are management-studio, studio-workbench, studio-evidence, studio-governance, studio-identity, studio-directory in native, shared and default modes, and studio-operations29. All processes exited successfully.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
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
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
~~~

## Static checks

Black, isort, Flake8 E9/F63/F7/F82 and mypy with explicit package bases and silent import following. Node syntax checks passed on the changed JS and MJS files. Whitespace checks passed.

~~~text
All done! ✨ 🍰 ✨
10 files would be left unchanged.
0
Success: no issues found in 10 source files
26 design references verified
README has all 5 required sections
Secret scan clean across 11 commit(s).
Python 3.12.16
v24.24.0
postgres (PostgreSQL) 17.12
~~~

The checks cover local integration only. No production data, provider calls, external release, remote lanes or soak. Cached dependency checks do not establish current advisory status. Native zoom, physical devices, screen readers and independent credential custody remain unqualified.

## Final repository regression

The clean checkout used MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. The disposable database stopped after testing. Seven existing skips cover broker conditions and missing optional protobuf support.

~~~text
$ python -m pytest -o addopts= -q -rs
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6305 passed, 7 skipped, 5 subtests passed in 376.93s (0:06:16)
$ git status -sb
## HEAD (no branch)
$ git rev-parse --short HEAD
1d9276a
~~~
