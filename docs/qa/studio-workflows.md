# Workflows qualification

The Studio, sandbox, submission, receipt, catalog, project router, review and Designer Python targets ran locally. Chrome exercised both roles, 59 destinations each, approval and withdrawal paths, comparisons, stale requests, file validation, keyboard controls, zoom and narrow screens. The focused run captured 16 editor and comparison screenshots in both themes at 1440, 1280 and 390 pixels plus 200% CSS zoom. See [examples](../studio-workflows.md). Manual screen reader review and remote services were outside this run.

A navigation failure was reproduced by holding the initial Graph Designer read. Tracking the opening read separately allowed navigation without releasing the existing write guards. The workflow check also caught an import diagnostic masked by an out-of-scope reference. The retry check waits for the incoming step and enabled action before pressing Enter.

Local evidence from pytest, Playwright and independent QA

```text
124 passed in 3.19s
Workflows passed · author, cost trace, revision, import rejection, comparison, independent approval and completed steps
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow
Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow
Export → import → export identical
Stale simulation discarded Draft changed. Validate again before export.
```

Seven changed JavaScript modules passed syntax checks. The existing web and Python audit reports passed validation. No fresh online dependency scan was run.
