# G4 review of workflow interoperability

Code Reviewer · 2026-12-28 · `d9fd1d30..ca79e4b0`

Reviewed the [brief](../briefs/workflow-interop.md), [plan](../plans/workflow-interop.md) and [ADR 253](../adr/253-workflow-interop.md).

**Pass.** No blockers or major findings. One minor documentation follow-up.

## Findings

[MINOR] [Comparison instructions](../workflow-interop.md#compare-the-runtimes) give the local commands. Brief item 3 also calls for hosted checks. Identify the Applications workflow, its invocation of `bash tools/check_applications.sh`, and link [engineering gates](../engineering-gates.md) for prerequisites. Open at the reviewed revision.

## Scope and correctness

The bounded parser checks exact fields and rejects duplicate keys and edges. Requiring each ready node's full parent set to match the preceding wave prevents partial joins and bypasses. The converter only constructs definitions. Execution uses fixed fixtures and locally supplied handlers. Core checks the commit count, dependencies and terminal node. Web compares independently declared waves, exact network fields, dependency results and grouped events. Both check that a failed branch blocks the join. The original checker, SDK exports and dependencies are unchanged. The diff includes both READMEs, operator guidance, the changelog and the hosted test invocation.

## Local evidence

Selected output from the focused runs with the existing Web build follows. An initial pytest run reported `61 passed in 3.79s` but shared coverage reporting failed with `no such table: tracer: (SQLITE_ERROR)`. The second run isolated the tests from configured coverage reporting. No coverage or hosted execution claim.

~~~text
$ python -m pytest -q -o addopts= tests/test_workflow_{migrate,parity}.py
.............................................................            [100%]
61 passed in 3.19s
$ python -m tools.workflow_parity
{"cases":6,"failed_branch_blocked":true,"passed":true,"rejected":8}
$ node --test apps/maple-web/tests/workflow-parity.mjs
✔ reject migration drift even for SDK-valid networks (2.036625ms)
✔ a failed synthetic branch prevents the SDK join (0.822292ms)
✔ Core and Web SDK runs honor the same dependency barriers (237.117584ms)
ℹ tests 3
ℹ suites 0
ℹ pass 3
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 275.014416
~~~
