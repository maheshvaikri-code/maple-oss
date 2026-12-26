# Phase 10 verification • 2026-12-26

Local synthetic qualification on Darwin arm64, Python 3.12.16, PostgreSQL 17
and NATS. Tests used isolated source archives, private temporary database
sockets and ephemeral loopback endpoints. Results overlap across selections.
No site connection, hosted CI or production rollout.

## Work record

- 458f8e0 recorded the [brief](../briefs/control-plane.md),
  [design](../adr/228-control-plane.md) and [plan](../plans/control-plane.md).
- 9e5d344 added federation. c126815 integrated distributed checks, offline
  simulation and loopback approval tests. 2de8756 added the authority,
  restricted login checks and running worker revocation.
- ddaa7ec added named CI evidence requirements. Lint detected long parameterized
  case names. 166c18e shortened the names in both tests and evidence contracts.
  All executable checks in this report use the latter code.
- cb89312 documented operations. Read the [code review](../reviews/control-plane.md),
  [independent QA](control-plane-independent.md), [security review](control-plane-security.md)
  and [privacy review](control-plane-privacy.md) for scope and boundaries.

## Governance and durable checks

Executed the governance job from runtime-quality, CI workflow and evidence
tests, and the durable CI selection with PostgreSQL, NATS and harness drills.
The control profile includes 32 new security and listener cases. The durable
profile includes five new PostgreSQL cases. Selected output follows.

~~~text
59 passed in 0.80s
governance: 59 distinct passing tests
56 passed in 6.95s
973 passed in 42.21s
durable: 973 distinct passing tests
~~~

## Combined installation checks

Ran the guide example from the installed package against a fresh tenant
database. A separate restricted login served the real enterprise listener.
Simulated the assigned reviewer before publishing a withdrawal. The simulation
left both stores empty. Removed database schema usage from the disposable
listener login after restoring the policy. Verified that the request remained
pending, then granted access again and checked the workflow decision. The
database access outage produced no decision record in either store.

A second probe held the policy row lock, submitted an acknowledgement over
another session and observed the runtime waiting via pg_stat_activity. Changed
the version and cleared grants in the locking transaction, committed, then
verified refusal and an empty aggregate. These are supplemental manual lab
probes. The automated two-process test exercises publication via the client.

~~~text
revoked 403 authority unavailable 403 restored 200
central {'east': {'allowed': 1, 'denied': 1}} local [(2, 'denied'), (3, 'allowed')]
blocked acknowledgement refused after version change, no stale central record
~~~

## Package, application and browser verification

Ran header checks, Black, isort, flake8, mypy and Bandit on maple and checked
format, imports, lint and types on all changed Python files. Built the wheel
and source archive offline. Ran tools/check_applications.sh, Web unittest
discovery with PostgreSQL and the local connected Chrome scenario.
Selected output follows.

~~~text
All 232 files have proper license headers
All done! ✨ 🍰 ✨
232 files would be left unchanged.
0
Success: no issues found in 232 source files
CHECKS_OK
11 files would be left unchanged.
Success: no issues found in 11 source files
Distribution secret scan clean for wheel and source archive.
96 passed in 4.67s
applications: 96 distinct passing tests
ℹ tests 105
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ tests 5
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 1.612s
OK
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

## Full regression

Ran python -m pytest -q -o addopts= -rs --tb=short with JUnit output from
a git archive of 166c18e. Enabled MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL
and supplied MAPLE_NATS_URL for the ephemeral broker. Selected output follows.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5679 passed, 7 skipped, 5 subtests passed in 296.47s (0:04:56)
~~~

Conditional skips match Phase 9. No Phase 10 tests skipped. Pytest also warned
about the unset asyncio fixture loop scope. Hosted CI, current dependency
advisories, physical multi-host enforcement, external identity providers,
production retention and performance limits remain unverified. No public
API exposure or deployment is part of this qualification.
