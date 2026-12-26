# G4 code review · Graph Designer

Code Reviewer · 2026-12-25 · 37e5087..ab3490a

Reviewed the [brief](../briefs/graph-designer.md), [plan](../plans/graph-designer.md) and [ADR 216](../adr/216-graph-designer.md). The change stays within the local designer scope. I checked package assets, loopback transport, role checks, compiler admission, concurrent saves, pinned simulation, run contents, draft history, routing and keyboard interaction. No new dependencies.

## Findings

| Severity | Location | Reproduction and recommendation | Resolution |
|---|---|---|---|
| Major | maple/designer/static/app.js, ruleForm | Remove amount from the example schema, open Large Invoice and apply unchanged. The select loses its missing key and the rule becomes unconditional. Keep the missing option and require an explicit correction. | Fixed in b738368 |
| Minor | maple/designer/static/canvas.js, draw | Insert Condition after Issue Payment. Both routes terminate at End and the two badges overlap. Group labels for a shared destination or offset the badges. | Fixed in b738368 |

## Evidence

Selected output from the original review run

```text
$ pytest -q tests/designer
============================== 32 passed in 4.34s ==============================
$ node --test tests/designer/canvas.test.mjs
ℹ tests 4
ℹ suites 0
ℹ pass 4
ℹ fail 0
$ node tests/designer/browser.mjs
Designer browser walk passed
```

Additional headless Chrome probes printed the condition key and rule text after the schema edit and the positions of the two route badges after inserting a condition.

```text
key ""
◇ Require approval
Large Invoice
node.enter · issue_payment
Always
  [ 'Yes', '388px', '761.5px' ],
  [ 'No', '388px', '761.5px' ]
```

## Recheck at b738368

The initial review returned the change to build. I reviewed the fixes, reran the canvas and browser suites and repeated both original probes. The editor retains the missing key, rejects an unchanged submission and preserves the original comparison. The canvas displays a single badge containing both outcomes.

```text
$ node --test tests/designer/canvas.test.mjs
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
$ node tests/designer/browser.mjs
Designer browser walk passed
```

Chrome probe output

```text
  [ 'Yes / No', '388px', '761.5px' ]
key "amount"
Missing state key. Restore it or explicitly choose another condition.
◇ Require approval
Large Invoice
node.enter · issue_payment
amount ≥ 10000
```

**Verdict** G4 passes at b738368. Both findings are resolved.
