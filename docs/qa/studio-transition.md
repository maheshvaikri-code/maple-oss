# Management Studio transition verification

29 December 2026. The [initial post-merge application workflow](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52555314193) passed the pilot but failed in the later native journey.

~~~text
locator.click: Timeout 6000ms exceeded.
~~~

The missing confirmation followed a click while the cached Access policy draft could already be visible. Studio ignores data actions while refreshing. A held snapshot reproduced that window. The browser found one available Discard button when the new assertion required zero.

~~~text
AssertionError [ERR_ASSERTION]: Expected values to be strictly equal:

1 !== 0
~~~

Making the view inert alone still exposed a visible control. The final change reserves button space during the loading state, restores interaction in a finally block and preserves focus when a user has moved to another control. The original confirmation clicks and timeout remain unchanged.

A concurrent local pilot run failed before preparing any proposals. An instrumented checkout localized a second failure to author session startup. Four subsequent instrumented runs passed. The exact cause is unknown. The test now addresses the key field directly, requires HTTP 200 for each initial snapshot and waits for the Submissions tool. Failure labels identify the role and stage without including keys or launch output. Two serial runs with the new checks produced the following results.

~~~text
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
~~~

Chrome native journey on disposable PostgreSQL 17, including the held snapshot, an HTTP 503 with a retained draft, Retry, and the existing two-step discard. The Python suite used a private database, loopback NATS and harness drill at 6e8d5192. Only browser tests and reports changed afterwards.

~~~text
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
..................................................                       [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6878 passed, 7 skipped, 5 subtests passed in 387.46s (0:06:27)
~~~
