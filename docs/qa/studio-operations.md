# Studio Operations verification • Phase 17

Code under test through b5fb548. Synthetic data on macOS with Python 3.12, PostgreSQL 17, SQLite and Chrome. [Independent QA](studio-operations-independent.md), [security](studio-operations-security.md), [code review](../reviews/studio-operations.md) and [site results](studio-operations-site.md) document separate checks.

## Work history

- Defined the read-only contract, source boundaries and acceptance matrix in f877b34 and 728faaa.
- Built strict Observe projection in 815408b, monitor and incident tracking in ab55cbe and Operations presentation in 1a67426. An early duplicate-key case led to strict decoding. Verified local outage and recovery and one monitored KVM client.
- Integrated sessions, launch options, browser navigation and lab in 6a95152. The ledger rejected repeated producer event IDs during fixture setup. Assigned unique IDs and retained matching parents.
- Review reproduced a false resolution after pruning and paused polling during unrelated drafts. Fixed both in 298bdb4. The browser walk then encountered a blocking discard confirmation. Added the confirmation in b5fb548 and verified the full walk.

## Focused results

Black, isort, mypy, Flake8 fatal errors and Bandit on changed Python sources, with Bandit restricted to tools. Pytest covered Studio, directory boundary, management transport and gate workflows with repository addopts cleared. Browser commands ran management-studio, studio-identity and studio-directory in default, shared and native configurations as applicable. The lab startup check parsed five profiles without persisting their credentials.

~~~text
All done! ✨ 🍰 ✨
9 files would be left unchanged.
Success: no issues found in 9 source files
0
CHECKS_OK
136 passed in 13.94s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
~~~

Inspected [desktop](studio-operations.png), [mobile](studio-operations-mobile.png), [trace](studio-operations-trace.png) and 200% reflow. Playwright checked light and dark at 1440, 1280, 390 and 1280 with 2× CSS zoom. Keyboard filtering and disclosure, draft preservation across a real timer tick, simulated 503, retry and partial-window labeling were exercised. CSS zoom is a reflow proxy. Manual assistive technology and native browser zoom certification remain open.

## Projection cost

One local series used five producers, 20 events per trace and a growing ledger, all events inside the 15-minute window. Times measure projection only. Bytes measure JSON serialization of the projection. Peak RSS includes fixture creation and prior steps in the same process. Concurrent tests can affect timings. The sample bounds displayed details but scans the full selected window. This series establishes no latency guarantee.

~~~text
1000 events 11.0 ms 74284 response bytes 43.7 MiB peak RSS
10000 events 109.1 ms 74705 response bytes 51.8 MiB peak RSS
50000 events 540.7 ms 75124 response bytes 80.3 MiB peak RSS
100000 events 1115.6 ms 75125 response bytes 115.8 MiB peak RSS
~~~

An additional private Chrome probe held the first Operations request open and simulated failure before any successful sample. The native browser runner uses reduced motion. Both the parent and independent QA browser runs exited zero. The code reviewer's separate runner required termination after assertions and lab exit, recorded in the review.

~~~text
Initial load, busy state, 503, No sample, keyboard retry and reduced motion passed.
~~~

## Clean archive regression

Two separate Git archives ran with private PostgreSQL sockets, separate loopback NATS servers, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Command used `python -m pytest -q -o addopts= -rs --junitxml="$T/reg.xml" --tb=short`. Pytest reported the unset pytest-asyncio fixture loop scope deprecation warning.

An existing second Python 3.12 environment with protobuf 7.37.1 and no NATS driver exercised the three protobuf and two missing-driver paths separately. Two transport capability exclusions remain by design. Counts overlap and must be kept separate.

~~~text
python -m pytest -q -rs -o addopts= tests/core/test_serialization.py tests/broker/test_broker_config_fidelity.py
51 passed in 0.27s
~~~

Initial integration 6a95152

~~~text
5854 passed, 7 skipped, 5 subtests passed in 310.16s (0:05:10)
~~~

Final code b5fb548

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5855 passed, 7 skipped, 5 subtests passed in 311.36s (0:05:11)
~~~
