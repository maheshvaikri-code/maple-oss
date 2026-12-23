# MAPLE Harness local preview qualification

December 23 · [Acceptance criteria](../briefs/harness.md) · [Guide](../harness.md)
· [Code review](../reviews/harness.md) · [Security](harness-security.md)
· [Independent operator](harness-independent.md)

## H1 and H2 · Policy, outcomes and exact dispatch order

The base install needs no database. Exercise the approved ticket, denied
post and five-case offline suite. The Python 3.8.20 smoke environment
excludes two live PostgreSQL cases. Its tests emit a pytest-asyncio
fixture scope deprecation warning. The same live cases run in the
3.11.18 and 3.12.16 isolated durable suites below.

```text
$ maple harness run --approve
{"attempted_tools": ["classify", "post"], "outcome_passed": true, "passed": true, "reason": "passed", "spent": 2, "trajectory_passed": true}
exit 0
$ maple harness run
{"attempted_tools": ["classify"], "outcome_passed": false, "passed": false, "reason": "approval_denied", "spent": 1, "trajectory_passed": false}
exit 1
$ maple harness test
{"cases": {"approved": {"expected_reason": "passed", "matched": true, "report": {"attempted_tools": ["classify", "post"], "outcome_passed": true, "passed": true, "reason": "passed", "spent": 2, "trajectory_passed": true}}, "budget": {"expected_reason": "cost_limit", "matched": true, "report": {"attempted_tools": ["classify"], "outcome_passed": false, "passed": false, "reason": "cost_limit", "spent": 1, "trajectory_passed": false}}, "tool_error": {"expected_reason": "tool_error", "matched": true, "report": {"attempted_tools": ["classify", "post"], "outcome_passed": false, "passed": false, "reason": "tool_error", "spent": 2, "trajectory_passed": true}}, "withheld": {"expected_reason": "approval_denied", "matched": true, "report": {"attempted_tools": ["classify"], "outcome_passed": false, "passed": false, "reason": "approval_denied", "spent": 1, "trajectory_passed": false}}, "wrong_output": {"expected_reason": "evaluation_failed", "matched": true, "report": {"attempted_tools": ["classify", "post"], "outcome_passed": false, "passed": false, "reason": "evaluation_failed", "spent": 2, "trajectory_passed": true}}}, "passed": true}
exit 0
$ python -m pytest tests/harness -o addopts= --tb=short -q
70 passed, 2 skipped, 1 warning in 0.08s
```

## H3 and H4 · Crash recovery and receipt permissions

The original and replacement workers used separate processes. An
independent PostgreSQL login approved each synthetic dispatch. The
SQLite provider committed before the child killed itself. Both receipts
were resubmitted and rechecked. The opaque case requires operator action.
The permissions tests checked a different workspace and another caller,
then compared history before and after inspection. One host, PostgreSQL
17.12 via private Unix sockets and pg8000 1.31.8.

```text
$ maple harness drill
{"keyed": {"approved": true, "calls": 2, "receipt_replayed": true, "run_id": "36f8f427-5f8b-4fb2-8b2f-b4ac3598231b", "state": "succeeded", "updates": 1}, "lab": "/tmp/maple-harness-enmtjcux", "opaque": {"approved": true, "calls": 1, "receipt_replayed": true, "run_id": "37b8bead-c449-4076-916c-155d1cfcbf23", "state": "needs_reconciliation", "updates": 1}, "passed": true}
$ python -m pytest tests/durable tests/harness tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
Python 3.11.18  255 passed in 12.12s
Python 3.12.16  255 passed in 12.38s
```

## H5 · Integration

The CLI tests initially collided with the durable test module during
collection. Giving tests/harness a package namespace fixed collection.
A later run overlapped edits to the CLI and SDK. Eleven imports failed
because the interpreter had cached an older runner without _MAX_COST.
The evidence below uses the frozen implementation. No test was removed.

Black, isort and Flake8 cover the CLI and harness package and tests.
Mypy covers maple and the Harness test modules. Pip check and pip-audit
cover the development environment with the editable project excluded
from vulnerability lookup.

```text
All done! ✨ 🍰 ✨
11 files would be left unchanged.
0
Success: no issues found in 118 source files
Success: no issues found in 5 source files
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
$ python -m pytest tests -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
2692 passed, 7 skipped, 5 subtests passed in 312.79s (0:05:12)
Missing-driver checks without the NATS extra
5 passed in 0.02s
Serialization with Protobuf 7.37.1
29 passed in 0.04s
```

Two transport policy skips apply to transports that do not declare enforcement.
The other five were exercised separately. See the [release checklist](../releases/harness.md).
