# Enterprise governance verification • 2026-12-26

Local candidate d86ef3e on feat/enterprise-governance, based on Phase 8
f7f8e00. Darwin arm64, Python 3.12.16, synthetic tenant data, temporary
directories, private PostgreSQL 17 sockets and local NATS. No site access or
publication. Counts below overlap and should not be summed.

## Work history and traceability

1. 337f513 recorded the [brief](../briefs/governance.md), [plan](../plans/governance.md)
   and [design decision](../adr/227-governance.md) after public module approval.
2. 2dbcdb8 implemented the journal. 9a000bc implemented access rules and human
   assignment checks. A provider exception regression caught an escaping error
   during development. The policy now refuses admission on provider exceptions.
3. fe284ba connected the public module, real listener tests and operator guide.
   d86ef3e requires every named scenario in the CI evidence checker.
4. [Code review](../reviews/governance.md), [independent QA](governance-independent.md),
   [security](governance-security.md) and [privacy](governance-privacy.md)
   cover the four acceptance criteria and residual risks.

## Local CI and artifact checks

Executed the governance step from runtime-quality, followed by the engineering
evidence and CI, gate and durable workflow tests. Rehearsed the durable selection
in a separate source archive with PostgreSQL, NATS and harness drills enabled.
Selected output follows.

~~~text
27 passed in 0.54s
governance: 27 distinct passing tests
56 passed in 5.50s
968 passed in 41.00s
durable: 968 distinct passing tests
All 229 files have proper license headers
All done! ✨ 🍰 ✨
229 files would be left unchanged.
0
Success: no issues found in 229 source files
CHECKS_OK
9 files would be left unchanged.
Success: no issues found in 9 source files
Distribution secret scan clean for wheel and source archive.
~~~

Checks included headers, Black, isort, flake8, mypy and Bandit on maple, plus
format, imports, lint and types on all changed Python files. Built wheel and
source archive offline. The installed guide example used one synthetic reviewer,
then revoked every grant and reopened the store to verify both versions. The
first standalone probe shadowed its time module with the guide's time function.
Correcting the probe to call time() left the documented example unchanged.
A second installed probe held a SQLite write lock, required refusal, released
it and submitted 200 admissions across eight threads. Selected output follows.

~~~text
{"evidence": "observed", "decisions": 2, "independently_reviewed_allows": 1, "by_classification": {"unknown": {"allowed": 0, "denied": 1}, "public": {"allowed": 0, "denied": 0}, "internal": {"allowed": 0, "denied": 0}, "confidential": {"allowed": 1, "denied": 0}, "restricted": {"allowed": 0, "denied": 0}}}
lock refusal verified, attempted 200 admitted 200 unique records 200
~~~

## Application regressions

Ran tools/check_applications.sh, Web unittest discovery with its PostgreSQL
test enabled and the Web connected Chrome test. Selected lines follow.

~~~text
96 passed in 4.31s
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
Ran 94 tests in 1.609s
OK
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

## Full regression

Ran from a git archive of d86ef3e with MAPLE_TEST_POSTGRES=1,
MAPLE_TEST_HARNESS_DRILL=1 and MAPLE_NATS_URL pointing at an ephemeral
loopback broker. Used python -m pytest -q -o addopts= -rs --tb=short
with JUnit output. Manually cross-checked all 27 required case names and their passing outcomes in the full XML.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5642 passed, 7 skipped, 5 subtests passed in 298.91s (0:04:58)
~~~

An extra attempt to use the full XML as focused evidence correctly refused
it with `Invalid governance evidence: empty suite or inconsistent test count`.
Pytest counted 5,654 including five subtests but emitted 5,649 case elements.
The focused gate requires matching totals and zero skips. It passed on the
dedicated governance job above. No gate changes or waivers.

The seven conditional skips also appeared in Phase 8. Pytest warned about
the existing asyncio fixture loop default. No governance cases skipped.
Hosted CI, fresh dependency advisories, multi-host enforcement and production
controls remain unverified.
