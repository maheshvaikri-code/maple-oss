# Studio operations review • aa8416c..b5fb548

Code Reviewer • G4 • 2026-12-26

Reviewed the [brief](../briefs/studio-operations.md), [contracts](../plans/studio-operations.md), [verification plan](../plans/studio-operations-verification.md) and [ADR 235](../adr/235-studio-operations.md).

## Findings

| Severity | Location at 6a95152 | Finding | Suggested correction | Status |
| --- | --- | --- | --- | --- |
| MAJOR | tools/_studio_telemetry.py:112, tools/_studio_monitor.py:303, tools/studio/operations.js:163–180 | Pruning through a recent error causes a false resolution. The ledger floor affects the forecast but the response hides the incomplete window. The UI presents the same empty state as a complete window. | Return coverage, label partial totals and trace gaps, and retain the last confirmed error incident until a complete sample confirms recovery. Test pruning followed by a complete clean window. | Fixed in 298bdb4 |
| MINOR | tools/studio/studio.js:189,270 | Navigating to Operations with an unsent policy draft silently suppresses subsequent automatic sampling. | Allow Operations polling with a draft or indicate that sampling has paused. Verify draft preservation. | Fixed in 298bdb4 |

## Evidence at 6a95152

Local disposable fixtures only. Ran `python -m pytest -p no:cacheprovider -q tests/test_studio_{monitor,telemetry}.py`.

```text
tests/test_studio_monitor.py ...........                                 [ 47%]
tests/test_studio_telemetry.py ............                              [100%]
============================== 23 passed in 5.01s ==============================
```

Separate local probe used the telemetry test's BASE event with status error and timestamp NOW minus one millisecond. Froze monitor time at NOW, sampled, called `ledger.prune(NOW, confirm=True)` on the temporary ledger, and sampled again without advancing time. Printed the Observe error incident and final projection.

```text
[('observe.errors', 'warning')]
[('observe.errors', 'resolved')]
{'events': 0, 'errors': 0, 'retries': 0, 'p95_ms': None, 'tokens': None, 'cost_nusd': None, 'used': 0, 'capacity': 100000, 'minutes_left': None, 'traces_truncated': False, 'traces': []}
```

## Scope and verdict

Checked the authenticated route, role separation, scoped aggregate reads, retry limits, trace graph, capacity math, UI refresh, and corresponding tests. A separate 100,000-event local ledger probe returned `100000 1.3573313750093803` (event count and elapsed seconds). Browser execution, client fault qualification, release documentation and full regression remain separate gates. No remote actions.

The initial review returned the major finding to G3.

## G4 recheck through b5fb548

Ran `python -B -m pytest -p no:cacheprovider -o addopts='' -q tests/test_studio_{monitor,telemetry}.py`.

```text
........................                                                 [100%]
24 passed in 1.44s
```

Repeated the original temporary ledger probe and printed the partial flag alongside each incident. The third sample used NOW plus 899,999 ms, when the retention floor matches the first millisecond in the window.

```text
[('observe.errors', 'warning')] False
[('observe.errors', 'warning')] True
[('observe.errors', 'resolved')] False
```

A Node probe invoked the actual poll function with an unsent draft, first on Operations and then on Access policy. It asserted one refresh on Operations and no additional refresh on the policy editor.

```text
Operations auto reads 1 draft /v1/jobs
```

Checked that b5fb548 confirms the discard dialog in the browser regression before returning to Overview.

Ran `node apps/maple-web/tests/studio-directory.mjs --native` in the private synthetic lab. The walk checks that a real automatic sample replaces the simulated partial window and the unsent rule survives navigation back to the policy editor.

```text
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
```

**G4 pass through b5fb548.** Both findings are resolved.

Browser runner caveat — all three success messages appeared and the private lab exited. The Node runner lingered with an open socket shared by Chrome helper and updater processes, as confirmed by lsof. I stopped only my own idle Node runner (exit 143). This run provides browser assertion evidence, with no clean runner exit claim.
