# Phase 18 verification • 2026-12-27

Tested through 8269020 in the local synthetic lab. [Independent QA](studio-control-independent.md), [code review](../reviews/studio-control.md) and [security and privacy](studio-control-security.md) accompany the [verification plan](../plans/studio-control-verification.md).

## Work history

- 66a7cfb and 65a3b43 defined the scope, decision boundaries, metrics and verification plan.
- 107c6e2 and 0f32387 introduced the projection and scoped storage. 4aaa593 added the view. 3f60695 wired managed sessions and the two-runtime lab.
- A failed browser assertion waited for a pending request while a refresh was still underway. d285c86 guards controls during sampling and distinguishes a retry response from a command response.
- G4 and G5 found invalid journal rows could escape the roster or grant a pause with invalid prerequisites. e69fbaf added stored state validation and regressions, including an expired request with a frozen clock. The native walk now ages one peer to check stale labeling. 8269020 fixed a type inference failure and guarded the Python 3.11 SQLite limit API.

## Local integration and recovery

Used a disposable PostgreSQL cluster and managed directory. Launched the actual Studio CLI in separate processes with the two-cluster rule map from the guide. Recorded a request, logged out and stopped the author. Launched the reviewer with the same private journal, compared notification IDs and approved. Replayed the decision and verified HTTP 400. Disabled only the lab runtime observer login, sampled again, restored the login, waited six seconds and checked the transition. This drill used a single active east cluster. The browser lab separately starts two PostgreSQL clusters, records west once and shuts down that peer.

~~~text
Author requested pause and exited cleanly.
New reviewer process recovered pending request, approved once, refused replay, preserved notification IDs.
Runtime reporting disabled and restored. Critical transition bypassed pause, Observe remained readable, recovery recorded.
~~~

## Capacity exercise

Eight configured names shared one real journal. A synthetic clock advanced by one minute for 1,441 rounds. Every tenth minute per cluster failed the runtime check. A fresh reader checked retention and coverage, then projected the fleet into JSON 20 times. Timing excludes collection from live databases. The 24-hour window was simulated. No full-rate soak or latency guarantee is implied.

~~~text
11528 observations ingested in 4.45 s
8 clusters, 11520 retained minutes, 90.00% observed, 192 hourly points, 200 events, 200 notifications
20 reports including JSON: median 38.3 ms, p95 41.6 ms, max 41.8 ms, 76060 bytes
~~~

## Static, focused and browser checks

Black, isort, mypy with explicit package bases, fatal Flake8 checks and Bandit on changed tools. The Python set also included changed tests for the formatting, type and lint checks. Focused pytest covered Studio, management transport, directory boundary and gate workflow tests. The native Playwright walk verified scoped data, stale peer, retry, approval, keyboard navigation, modal dismissal, focus return, reduced motion, overflow and notification download. The separate initial failure probe held the first sample before returning HTTP 503.

Reviewed [light](studio-control.png), [dark](studio-control-dark.png), [mobile](studio-control-mobile.png) and reflow screenshots. Tested 1440, 1280, 390 and 1280 with 2× CSS zoom. Native browser zoom and manual screen-reader certification remain open. One independent browser runner lingered at teardown. The integrated parent browser sequence completed with exit code 0.

~~~text
All done! ✨ 🍰 ✨
8 files would be left unchanged.
Success: no issues found in 8 source files
0
CHECKS_OK
184 passed in 14.87s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Control Center busy state, initial 503, No sample, keyboard retry and private origins passed.
~~~

Run the browser scripts in apps/maple-web/tests with Node. Use management-studio.mjs, studio-identity.mjs and studio-directory.mjs. Repeat the last with --shared and --native.

## Regression

Each Git archive used a private PostgreSQL socket, its own loopback NATS server, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Ran `python -m pytest -q -o addopts= -rs --junitxml="$T/reg.xml" --tb=short`. The existing pytest-asyncio fixture loop scope warning remains. All three runs exited zero. Results overlap.

~~~text
d285c86
5888 passed, 7 skipped, 5 subtests passed in 306.81s (0:05:06)
e69fbaf
5903 passed, 7 skipped, 5 subtests passed in 308.77s (0:05:08)
8269020
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5903 passed, 7 skipped, 5 subtests passed in 311.44s (0:05:11)
~~~

An existing Python 3.12 environment with protobuf and without the NATS driver also exercised the three protobuf and two missing-driver cases. Two transport security tests remain inapplicable for transports that declare no policy enforcement.

~~~text
python -m pytest -q -rs -o addopts= tests/core/test_serialization.py tests/broker/test_broker_config_fidelity.py
51 passed in 0.26s
~~~
