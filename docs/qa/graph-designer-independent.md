# Graph Designer independent QA

[ROLE: QA Engineer] · 2026-12-25 · G5 · [Brief](../briefs/graph-designer.md) · [ADR 216](../adr/216-graph-designer.md)

**Designer QA passes at d4df108.** Initial review covered 37e5087..ab3490a. One issue returned to G3 and passed retest. The repository-wide regression and security verdict are separate from this focused offline check.

## Findings

On ab3490a, open an auditor session before the first save. Choose State & settings, then close it and choose Guardrails. The dialogs displayed these errors.

```text
Cannot read properties of undefined (reading 'graph')
Cannot read properties of undefined (reading 'policy')
```

Graph JSON also opened without a document. Medium severity. Commit d4df108 defers the controls. The new early-auditor regression in browser.mjs confirmed zero enabled main buttons before the first save. The same auditor loaded v1 through Versions and saw a disabled Workflow ID containing invoice_review.

## Acceptance checks

All checks used temporary local SQLite stores, synthetic data and loopback HTTP. Chrome ran headless with external page requests blocked. Touch used Chrome emulation.

| Workflow | Executed evidence | Result |
|---|---|---|
| Typed editing and stage binding | Added a boolean state field and a node.exit deny rule through forms. Validated via the running service. | Pass |
| Routing | Inserted Task, Condition and Parallel individually after issue_payment, validated and undid each. Browser regression also dragged a task from the palette. | Pass |
| Movement and access | Enter and ArrowRight, mouse drag, phone tap and touch drag at 390 px. Checked document width and accessible node name. | Pass |
| Revisions and drafts | Saved v1 and v2, rejected stale save, compared the policy threshold and kept seven draft nodes after inspection and malformed import. Concurrent same-base saves yielded a single winner. | Pass |
| Simulation and inspection | Interrupted and approved runs on v1. Auditor opened the completed run after v2 and saw the original 10000 threshold. Storage tests checked decision order, parallel coverage and fixture exclusion. | Pass |
| Read-only and local scope | Auditor API writes returned 403. Server suite exercised invalid tokens, host and origin rejection, static allowlist, duplicate keys, non-finite numbers, malformed Unicode and safe errors. | Pass |

Additional Chrome probe output on d4df108

```text
typed field and node.exit { valid: true }
touch delta 40.119232177734375
errors []
```

## Boundary probes

Used test_studio.py's document with both coordinates set to each value, then linear graphs terminating at send. Padded list requests with spaces to the indicated byte counts. These probes ran on ab3490a. The fix changed only browser files and browser tests.

```text
-1 Use pairs of integer coordinates from 0 to 5000 for existing nodes.
0 {'valid': True}
1 {'valid': True}
4999 {'valid': True}
5000 {'valid': True}
5001 Use pairs of integer coordinates from 0 to 5000 for existing nodes.
63 {'valid': True}
64 {'valid': True}
65 Define between 1 and 64 nodes.
524287 200
524288 200
524289 400
```

## Focused regression on d4df108

Output excerpts. Pytest also warned about an unset asyncio_default_fixture_loop_scope.

```text
$ python -m pytest -o addopts= -q tests/designer
32 passed in 0.13s
$ node tests/designer/browser.mjs
Designer browser walk passed
$ node --test tests/designer/canvas.test.mjs
ℹ tests 4
ℹ suites 0
ℹ pass 4
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 28.347917
```
