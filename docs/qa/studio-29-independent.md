# Studio 29 independent QA · 27 December 2026

**G5 QA verdict — PASS for the scoped local checks.** Tested 539a171..1d9276a on macOS with Python 3.12, disposable PostgreSQL and repository Playwright using Chrome. The original screenshot review covered 8e595cc. Subsequent changes through 45b5e23 touched only documentation, images, the disposable submission handler and its tests. Security sign-off and repository-wide regression checks remain separate.

| Acceptance area | Executed checks and observed result |
| --- | --- |
| Incidents | Isolated PostgreSQL snapshots matched across reads. Wrong role and tenant denied, outside workspace empty. Checked stale events, unavailable links, configured node, generation, agent, evaluation and Observe correlation. Chrome showed “Do not retry” for uncertainty, independent approval guidance and keyboard focus return. |
| Trends | All four window boundaries, exact filters, tampered payload, retention and partial coverage passed. Empty metrics stayed null. Recorded zero usage remained distinct. Exact cost of 2^122 + 3 survived projection as a string. Keyboard filtering and empty results passed in Chrome. |
| Extensions | Verified scoped metadata and redaction, missing declarations, release refusal and version conflict. Chrome showed the owner, permissions and approved release, then readiness after removing the unapproved version. |
| Submissions | Scope denial, altered proposals, stale policy, duplicate submit, exhausted key attempts, queue capacity, concurrent decisions and failed execution replay passed. Linear, parallel and first-route conditional runs completed in isolation. Chrome denied author approval and accepted the independent reviewer once. |
| Presentation | Reviewed a contact sheet of 32 Playwright captures across the four surfaces in both themes at 360, 1280 and 1440 pixels and 1280 with CSS zoom 200%. No page-width overflow or obvious collisions. Reduced motion enabled. No assistive technology or physical device testing. |

## Evidence

Initial pytest without PostgreSQL opt-in reported one skip. Enabled the local fixture and ran the complete focused selection twice, including a second run with inline pytest session probes for graph limits and policy overrides. A pytest-asyncio configuration deprecation warning appeared on both runs.

```text
$ MAPLE_TEST_POSTGRES=1 pytest -o addopts= -q tests/test_studio_{submissions,extensions,trends,incidents}.py
....................................                                     [100%]
36 passed in 1.34s

63 completed
64 completed
65 rejected, empty queue
max_steps refused
required_stages refused
....................................                                     [100%]
36 passed in 2.21s

$ python -m tools.design_references
26 design references verified
$ MAPLE_STUDIO_SHOTS=/tmp/qa29.5UmhEB node apps/maple-web/tests/studio-operations29.mjs
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
```

Additional inline Chrome probes used scripted request failures and stale data against the mounted components. The initial probe matched both the error copy and Retry with a broad text locator. Selecting the button by role resolved the probe error. Keyboard retries reached an empty queue. Markup supplied as proposal text produced no image element.

```text
Could not read the latest evidence. Check reporting access and retry.
Incident source unavailable.
lab · Read only · No uncertain, pending approval or failed runs.
Queue recovered, stale proposal inert, no approval controls
```

## Authoring profile recheck at 45b5e23

The same PostgreSQL-enabled selection and Chrome walkthrough passed again. Four new rejection cases covered hybrid graphs, single routes, shared destinations and unreachable nodes. Each left the queue empty. Additional inline pytest session probes submitted generated definitions and approved those accepted. The last column of the probe output counts completed nodes.

```text
........................................                                 [100%]
40 passed in 1.34s
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.

conditional 1 rejected
conditional 2 completed 2
conditional 3 completed 2
conditional 61 completed 2
conditional 62 completed 2
conditional 63 rejected
parallel 1 rejected
parallel 2 completed 4
parallel 3 completed 5
parallel 7 completed 9
parallel 8 completed 10
parallel 9 rejected
self 2 rejected
linear 63 completed 63
linear 64 completed 64
linear 65 rejected
```

The self case targets the entry from one of two conditional routes. At 45b5e23 the Routes editor allowed adding up to 62 rows in either mode, although graph validation rejects parallel forks above eight branches. A direct GraphDefinition check on the 62-branch fixture returned `invalid fork`. Rejection occurs before the lab can store a proposal, preserving the admission boundary.

## Semantic status colors and parallel editor recheck at 1d9276a

**PASS.** Chrome validated a fully populated eight-branch parallel workflow with Add path disabled. The governance walkthrough switched a nine-path conditional draft to parallel, retained the ninth name, blocked review with an eight-branch explanation and recovered after removal. This closes the earlier editor finding.

Reviewed a new contact sheet of 48 Chrome captures for six surfaces, adding Run history and Comparison to the previous four. Both themes and all four viewport settings passed the horizontal overflow check. Workbench status text remained visible and exceeded 4.5 to 1 contrast against its chip background. Inline Playwright probes read computed Operations count colors in each theme. Zero counts used normal text. All four nonzero categories matched the labeled run states.

| Operations label | Count | Light RGB | Dark RGB |
| --- | --- | --- | --- |
| Queued | 3 | 21, 86, 173 | 147, 196, 255 |
| Awaiting approval | 1 | 119, 80, 0 | 255, 218, 99 |
| Needs reconciliation | 1 | 175, 38, 57 | 255, 155, 169 |
| Succeeded | 5 | 9, 101, 67 | 118, 228, 178 |

The same PostgreSQL-enabled focused selection and two local Playwright programs produced the following results. The final lines are excerpts from the inline Chrome probe of Comparison and Routes.

```text
........................................                                 [100%]
40 passed in 1.92s
$ MAPLE_STUDIO_SHOTS=/tmp/qa29colors.sRepoR node apps/maple-web/tests/studio-operations29.mjs
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
$ node apps/maple-web/tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.

  [ 'Events', '+4', 'signal-blue' ],
  [ 'Errors', '0', 'signal-neutral' ],
  [ 'Mean quality (bp)', '-1375', 'signal-danger' ],
Eight parallel branches validated with Add path disabled.
```
