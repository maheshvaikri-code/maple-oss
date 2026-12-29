# Independent G5 QA · Studio pilot

**PASS for the synthetic rehearsal.** No defects of any severity observed in the focused checks. QA Engineer, 2026-12-29, `56e6015f..32b0a88d`. macOS, Python 3.12.16, PostgreSQL 17.12, Node 24.24.0, Playwright with Chrome.

| Brief | Independent check | Result |
| --- | --- | --- |
| 1 | Inspect as author and reviewer, filter by decision, refresh and return. Inject stale and unresolved details. | Role-specific actions, separate execution labels and restored focus passed. Unresolved showed the operator warning without dates or decision controls. |
| 2 | Withdraw 1.0, reject 2.0 and approve 3.0 in separate role contexts. Drop the committed approval response and re-inspect. | Digests and private receipts matched. Only 3.0 reported a completed run. The key cleared and the observed writes included one approval. |
| 3 | Check delayed, failed, empty and recovered reads, keyboard navigation, reduced motion and both themes. Inspect queue and unresolved screenshots across 360, 1280, 1440 and 200% CSS zoom. Check workflow configuration and read the runbook. | No clipping observed in sampled panels. The workflow test requires the pilot with UI checks. |

## Captured evidence

Both consecutive browser runs exited 0 with the same output. The first used a temporary screenshot directory.

~~~text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/studio-pilot.mjs --ui
queue light minimum badge contrast 5.77
queue dark minimum badge contrast 6.39
Pilot keyboard filter passed.
Pilot focus return passed.
Pilot failed and empty reads passed.
unresolved light minimum badge contrast 6.33
unresolved dark minimum badge contrast 8.57
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
~~~

Focused regression output excerpt, including receipt publication failures, queue bounds and failed execution. pytest-asyncio warned about its unset default fixture loop scope.

~~~text
$ python -m pytest -q tests/test_studio_{pilot,receipts,submissions}.py
============================== 20 passed in 4.74s ==============================
~~~

Hosted CI, the full regression suite, screen reader testing and human acceptance remain outside this independent run. Security sign-off is separate.
