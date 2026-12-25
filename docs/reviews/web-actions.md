# Phase 6 · independent reviews

[Scope](../briefs/web-actions.md) · [Evidence](../qa/web-actions.md) · [ADR 195](../adr/195-offline-action.md)

Three fresh reviewers returned implementation 49e6557 to development. All signed off on 6b2facc after rechecking the correction.

| Gate | Finding | Disposition |
|---|---|---|
| G4 code | Major. Recomputing the deadline from the wall clock allowed 35 seconds after skew. | Pass. The destination retained the 30-second cutoff. All 56 Node tests passed. |
| G5 security | Hold for the same expiry defect and possible dispatch after closing during tab lookup. | Pass. Checked cancellation and clock limits before injection, inspected browser regression and ran seven policy tests. |
| G5 QA | A 10 ms API delay let a confirmation through at 30,009 ms. | Pass. Reran the probe, seven policy tests and the Chromium extension suite. |

QA probe after correction

```text
{ mono: 30009, deadline: 130000, passesDestinationTimeCheck: false }
```

The browser permission set remains activeTab and scripting. The operator must control the offline origin. If the browser loses a response after dispatch there is no guarantee of rollback. The popup reports uncertainty and does not retry.

## Project review

The independent project reviewer passed f0596a5 for local handoff. Scope, review closures, QA evidence, working tree and ZIP checksum were checked. No release authorization.
