# Phase 44 · Studio rehearsal evidence

29 December 2026 · macOS arm64 · Python 3.12 · PostgreSQL 17 · Chrome with Playwright 1.61.1. Local disposable accounts and databases. No production credentials, external requests from the tested pages or customer data. [Reproduction and manual acceptance checklist](../studio-pilot.md).

## Real handoff

Ran node apps/maple-web/tests/studio-pilot.mjs --ui using separate author and reviewer contexts. Three author submissions, one withdrawal, one rejection and one approval. The browser intercepted the real approval response after the server recorded it. Both decision buttons and the cleared key field remained disabled. The reviewer recovered via the queue. Both role endpoints agreed on the final states. The one completed workflow returned a run ID and the classify and review nodes. The temporary evidence directory held three distinct private receipts matching the scope hash, proposal digests, policy versions, actions, roles and timestamps. The test checked the write sequence, cookies and browser storage.

## Interface and failure coverage

The [desktop queue](studio-pilot-queue.png) and [mobile queue](studio-pilot-mobile.png) show the actual synthetic rows. Automated layout checks covered the queue and an unresolved detail in both themes at 1440, 1280, 1280 with 200% CSS zoom and 360 pixels with reduced motion. Screenshots exposed inconsistent button wrapping at 200%. Added a failing horizontal alignment assertion and changed the row layout to a responsive grid. Rechecked alignment after the change. The keyboard test uses native select typeahead because arrow handling varies by platform. Tab and Enter traverse the filtered result and return to its Inspect button.

The test intercepted queue reads for delayed loading, HTTP 503, empty, stale and unresolved views. These UI fixtures are separate from the lost acknowledgement test. Existing Python tests exercise actual refusal and receipt failure paths. Contrast results cover badges only. This is not a screen-reader audit, browser-native zoom test, mobile device trial or customer sign-off.

~~~text
queue light minimum badge contrast 5.77
queue dark minimum badge contrast 6.39
Pilot keyboard filter passed.
Pilot focus return passed.
Pilot failed and empty reads passed.
unresolved light minimum badge contrast 6.33
unresolved dark minimum badge contrast 8.57
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio receipt matched the independently approved digest.
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
~~~

The second browser command was node apps/maple-web/tests/studio-operations29.mjs --receipts. The focused Python selection covered submissions, receipts, existing CI contracts and the pilot workflow test. Static checks included Node syntax, Black, isort, Flake8 and mypy on the new Python test, design references, headers, README and outgoing history.

~~~text
31 passed in 0.11s
1 file would be left unchanged.
0
Success: no issues found in 1 source file
26 design references verified
All 239 files have proper license headers
README has all 5 required sections
Secret scan clean across 5 commit(s).
~~~

Full suite with private PostgreSQL, loopback NATS and the harness drill at 32b0a88d, then alternate serialization and broker configuration tests with protobuf and no NATS driver. Two remaining transport cases do not implement the relevant security capability.

~~~text
..................................................                       [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6878 passed, 7 skipped, 5 subtests passed in 392.48s (0:06:32)
51 passed in 0.28s
~~~
