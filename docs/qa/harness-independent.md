# Independent harness verification

G5 · QA Engineer · 2026-12-23 · [Brief](../briefs/harness.md)

**PASS** for the harness changes since `cde65c5` through `cbe98d0`.
Excluded unrelated README changes. Used Python 3.12.16, PostgreSQL 17.12,
fresh private Unix sockets and an offline wheel build. Security signs
separately. The release kit and repository-wide checks belong to integration.

## H1 and H2 · Dispatch and evidence

Executed the [guide](../harness.md) commands and Python example. The
base install had no pg8000. All five offline cases matched. The approved
ticket succeeded. Withholding approval stopped before post with exit 1.

```text
{'passed': True, 'reason': 'passed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': True, 'trajectory_passed': True}
{"attempted_tools": ["classify", "post"], "outcome_passed": true, "passed": true, "reason": "passed", "spent": 2, "trajectory_passed": true}
{"attempted_tools": ["classify"], "outcome_passed": false, "passed": false, "reason": "approval_denied", "spent": 1, "trajectory_passed": false}
```

Independent SDK probes used a zero-cost tool with varying name lengths
and plan sizes. CLI probes parsed JSON and asserted exit codes for
`run --approve --max-cost`. Columns give input, exit code and reason.

```text
names [(0, 'ValueError'), (1, 'passed'), (127, 'passed'), (128, 'passed'), (129, 'ValueError')]
calls [(255, 'passed'), (256, 'passed'), (257, 'call_limit')]
-1 2 INVALID_ARGUMENT
0 1 cost_limit
1 1 cost_limit
2 0 passed
3 0 passed
9007199254740990 0 passed
9007199254740991 0 passed
9007199254740992 2 INVALID_ARGUMENT
```

Reproduced the shared mutable expectation and oversized budget defects
before the fix. Re-ran `python -m pytest tests/harness/test_runner.py -q -o addopts=`
after `c8bce0b`. Tests include pre-dispatch refusals, callback mutation,
deadline checks, duplicate names, errors, redaction and order.

```text
FAILED tests/harness/test_runner.py::test_handler_cannot_rewrite_expectation
FAILED tests/harness/test_runner.py::test_oversized_budget_fails_before_dispatch[costs]
FAILED tests/harness/test_runner.py::test_oversized_budget_fails_before_dispatch[max_cost]
3 failed, 38 passed in 0.04s
41 passed in 0.03s
```

## H3 and H4 · Recovery and inspection

Added the durable extra to the fresh wheel environment. Activating that
environment removed PostgreSQL from PATH and the drill correctly refused.
Restored the documented PATH and ran `maple harness drill`. Output below
projects the two cases without private identifiers.

```text
{"error": "DRILL_POSTGRES_REQUIRED"}
{'keyed': {'approved': True, 'calls': 2, 'receipt_replayed': True, 'state': 'succeeded', 'updates': 1}, 'opaque': {'approved': True, 'calls': 1, 'receipt_replayed': True, 'state': 'needs_reconciliation', 'updates': 1}}
```

Submitted a synthetic protected ticket in a separate private cluster.
Ran the guide's inspect command as submitter in lab and in an unauthorized
workspace. Compared history before and after. Printed exit, state,
next action and error from the two CLI responses.

```text
0 awaiting_approval Request independent review of this revision. None
1 None None FORBIDDEN
History unchanged
```

## H5 · Installation and regression

Built a test wheel from an archive plus the updated harness sources.
Verified matching source files against the checkout. Ran offline
`uv pip check` after each install. Ran
`python -m pytest tests/durable tests/harness -o addopts= -q` with
both PostgreSQL and harness drill tests enabled in a fresh private cluster.
pytest-asyncio warned about the unset default fixture loop scope.

```text
Checked 14 packages in 0.85ms
All installed packages are compatible
Checked 17 packages in 0.31ms
All installed packages are compatible
251 passed in 12.29s
waiting for server to shut down.... done
server stopped
```
