# Studio policy refresh qualification

29 December 2026 · [Initial post-merge failure](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52564663466). The pilot and delayed navigation checks passed, but the native browser timed out waiting for the confirmation after retrying a failed snapshot. Retry replaced the error message before the fetch completed and left cached actions exposed.

Extended the same controlled snapshot check to the Retry action. Before the correction Chrome showed the following result.

~~~text
AssertionError [ERR_ASSERTION]: Retry

null !== 'true'
~~~

The shared refresh now restores controls after the loading guard clears. Both held responses must show a retained draft, an inert workspace and no actionable Discard. Both must restore focus to main. The existing two-step discard still runs with the original timeout. Ran the native directory journey and the two-role pilot with UI checks in sequence.

~~~text
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
queue light minimum badge contrast 5.77
queue dark minimum badge contrast 6.39
Pilot keyboard filter passed.
Pilot focus return passed.
Pilot failed and empty reads passed.
unresolved light minimum badge contrast 6.33
unresolved dark minimum badge contrast 8.57
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
~~~

Full suite at 86f5d310 with disposable PostgreSQL, loopback NATS and the harness drill.

~~~text
..................................................                       [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6878 passed, 7 skipped, 5 subtests passed in 396.87s (0:06:36)
~~~
