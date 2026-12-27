# Phase 11 verification • 2026-12-26

Candidate 6143410 on feat/governance-operations, based on 945838c. Darwin
arm64, Python 3.12.16, private PostgreSQL 17 socket clusters and local NATS.
See the separate [Linux client exercise](governance-ops-site.md) for the
bounded monitoring window. The selections below overlap.

## History and acceptance criteria

- 3b4fd82 recorded the [brief](../briefs/governance-ops.md), [design](../adr/229-governance-ops.md)
  and [plan](../plans/governance-ops.md). No changes to public Python APIs.
- d29a90b added the disposable recovery drill. 1e9948f recorded the monitored
  client exercise against the existing admission path. These cover criteria
  4 and 5 separately. Remote clients never ran a production service.
- 7d5d714 added JSON validation, comparison, offboarding and baseline checks.
  38747b1 added restricted database logins and transactional proposal decisions.
  Negative tests initially exposed duplicate records and runtime privilege
  overlap. The final checks reject both at the SQL boundary.
- 96b9786 integrated the terminal interface. The initial console test failed
  to collect before implementation. A type check then caught an unvalidated
  decoded test result. The corrected test verifies a dictionary before use.
  Criteria 1–3 cover access changes, independent review, denial and dashboard
  drift through both service APIs and the terminal.
- 6143410 extended CI evidence requirements to all 37 new cases. e010fde
  documented the [operator workflow](../governance-ops.md).

## Focused checks

Ran the governance step from runtime-quality, followed by the evidence and
workflow tests. Ran the durable CI pytest selection on a separate clean archive
with PostgreSQL, NATS and harness drills. Selected output follows.

~~~text
85 passed in 1.72s
governance: 85 distinct passing tests
56 passed in 11.40s
984 passed in 57.22s
durable: 984 distinct passing tests
~~~

## Recovery and operator continuity

Ran python -m tools.governance_recovery. In a second disposable pair,
executed the provisioning and JSON examples from the operator guide.
Used separate noninteractive console processes with NO_COLOR enabled for
each operation. Established a pending proposal, recorded its confirmation,
then verified the streaming pair and a durable cutover receipt before
stopping the writer and promoting the local standby. Required the identical
confirmation, denied author approval, approved as the reviewer and denied
replay. Verified the exact snapshot and approved a separate offboarding
proposal. Both pairs were stopped by their lab context managers.

~~~text
{"grants": 1, "recovered": {"allowed": 1, "denied": 1}, "resumed": {"allowed": 2, "denied": 2}, "stale_ack_refused": true, "version": 2, "writer_loss_denied": true}
pending change recovered, same confirmation, self-review and replay refused, approved version 2
offboarded after promotion, version 3
~~~

## Quality and compatibility

Checked license attribution, Black, isort, flake8, mypy and Bandit on maple.
Checked formatting, imports, lint and typing on changed Python files. Built
the wheel and source archive offline. Ran tools/check_applications.sh, Web
unittest discovery with PostgreSQL and the connected Chrome test. Selected
output follows.

~~~text
All 234 files have proper license headers
All done! ✨ 🍰 ✨
234 files would be left unchanged.
0
Success: no issues found in 234 source files
CHECKS_OK
10 files would be left unchanged.
Success: no issues found in 10 source files
Distribution secret scan clean for wheel and source archive.
96 passed in 9.37s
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
Ran 94 tests in 3.556s
OK
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

## Full regression

Ran python -m pytest -q -o addopts= -rs --tb=short with JUnit output from
a clean git archive of 6143410. Enabled MAPLE_TEST_POSTGRES and
MAPLE_TEST_HARNESS_DRILL and provided the ephemeral MAPLE_NATS_URL.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5716 passed, 7 skipped, 5 subtests passed in 305.74s (0:05:05)
~~~

The seven conditional skips match Phase 10. No Phase 11 cases skipped.
Pytest emitted the existing asyncio fixture loop scope warning. The separate
tooling Bandit scan flagged /tmp in the recovery lab. The [security review](governance-ops-security.md)
verified mode 0700 for the unique private workspace under the sticky parent.
The package scan passed. No test or scanner was disabled.

[Code review](../reviews/governance-ops.md), [independent QA](governance-ops-independent.md)
and [privacy review](governance-ops-privacy.md) cover the local candidate.
Current dependency advisories, hosted CI, production failover, sustained
performance and retention for real identities remain unverified.
