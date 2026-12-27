# Phase 20 • Runtime orchestration verification

Private checkout. Python 3.12 on macOS. Baseline dbadecc. The [brief](../briefs/studio-orchestration.md) and [plan](../plans/studio-orchestration.md) precede the component commits. The [independent QA matrix](studio-orchestration-independent.md), [security decision](studio-orchestration-security.md), [code review](../reviews/studio-orchestration.md) and [site record](studio-orchestration-site.md) cover separate gates.

## Work history and findings

1. Created feat/studio-orchestration from the Phase 19 worktree. Froze placement, ledger and process contracts. Three independent packages initially passed 43, 9 and 35 tests.
2. The controller test initially failed collection before implementation. The first integrated run then found a fixture setting time earlier than ledger creation. Anchored its fake clock to the next second. The real PostgreSQL workflow and all initial component tests passed. The first archive at effc928 finished with the result below.
3. Independent G4 reproduced an old controller launching a queued seventeenth task after takeover. The new regression failed with an extra call at index 16. Commit 38066f0 revalidates authority in the dispatch thread. It also parameterizes the static snapshot length comparison flagged by Bandit. G4 reran the probe successfully.
4. Added bounded standby and refusal to initialize unrelated nonempty databases. Fixed a missing list annotation in the timeout test. Requalified 4f84988. The physical exercise used 4d936ef before those changes. See the separate site record for timing and limits.

~~~text
92 passed in 0.56s
6070 passed, 7 skipped, 5 subtests passed in 330.72s (0:05:30)
~~~

## AC1–2 • Demand and failures

The documented CLI and status example returned matching counts. A second run used 16 logical hosts with eight slots each, 16 tenants, quota 32 each, three attempts and 256 square tasks. All children ran locally with at most 16 active at once.

~~~text
{"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
{"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
0 {"done": 256, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
~~~

An additional seeded placement simulation varied skill, capacity, quotas and attempts and injected roughly 10% negative replies. It asserted conservation of jobs, stable terminal records, matching skills and tenants, quarantine exclusion and every ceiling on each wave. Random policies deliberately allowed tenants with no matching hosts and permanent loss of capacity. Queued work is visible and can remain stranded. These are simulated transitions, not throughput measurements.

~~~text
seed 20261227 batches 1000 jobs 126227 waves 9238 peak reservations 67 verified transitions to done 53193 failed 2001 queued 71033
~~~

## AC3 • Real local process exit

The first process exited with code 42 from its executor after committing a reservation. A separate CLI standby used the same private ledger, input and real clock. Two one-slot hosts, quota one, three tasks, two attempts. It retried the interrupted task on the other host after expiry.

~~~text
exit 42 revision 1 first running
60.53 seconds 0 {"done": 3, "failed": 0, "quarantined": 1, "queued": 0, "revision": 5, "running": 0}

quarantine ['east'] attempts [2, 1, 1]
~~~

## AC4–5 • Local checks and site

Black and isort checks, mypy with explicit package bases and silent imported modules, and flake8 E9/F63/F7/F82 ran on all nine changed Python files. Bandit reports two low severity subprocess findings reviewed by security. No scanner suppression. Targeted pytest covered Studio, directory, management and gate workflow files. Playwright ran management-studio, studio-identity and studio-directory including shared and native modes. No browser UI changed.

~~~text
All done! ✨ 🍰 ✨
9 files would be left unchanged.
Success: no issues found in 9 source files
0
FORMAT_TYPES_FATAL_LINT_OK
354 passed in 18.69s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
~~~

## Final regression

Fresh git archive at 4f84988, private PostgreSQL 17 Unix socket, loopback NATS and harness drills enabled. Executed python -m pytest -q -o addopts= -rs with JUnit output. The durable workflow test from tests/durable/test_studio_pool_step.py ran in this suite. A separate reference environment ran tests/core/test_serialization.py and tests/broker/test_broker_config_fidelity.py with protobuf available and the alternate driver condition. Its 51 checks overlap the suite. Two security capability exclusions remain.

~~~text
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6074 passed, 7 skipped, 5 subtests passed in 316.41s (0:05:16)
51 passed in 0.27s
<testcase classname="tests.durable.test_studio_pool_step" name="test_pool_step" time="0.071" />
~~~
