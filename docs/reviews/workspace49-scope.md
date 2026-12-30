# Enterprise Workspace · G6 entry audit

Project Reviewer · 30 December 2026 · `fea7e6c8..f36fbb6a`

**Scope approved for the private synthetic preview.** G6 entry takes effect only after the [qualification record](../qa/workspace49.md) includes the final repository regression result with no failures, accounts for skips, and the evidence is committed with a clean tree. The earlier broad run predates fixes. Any failure returns to G5. This decision grants no merge, publication or deployment authority.

## Acceptance evidence

The [brief](../briefs/workspace49.md), [amended plan](../plans/workspace49.md) and [ADR 262](../adr/262-workspace-enterprise.md) agree on the lab boundaries. The [independent QA report](../qa/workspace49-independent.md) records 172 Workspace tests and the two-process browser exercise. The following checks cover each promise.

| Brief | Evidence and scope |
|---|---|
| 1 · Identity | Identity and enterprise tests cover expiry, revocation during work, tenant and role isolation, and rejection of mismatched peer assignments or login modes. The supplemental Chrome drill used signed synthetic identity and loopback TLS. |
| 2 · History and review | Browser checks search a prior question and review on a second gateway. Enterprise tests show one competing decision loses, a receipt survives restart, and age-based archiving allows restoration. Reviewers cannot read prior turns. |
| 3 · Specialists | Agent and enterprise tests cover grounded follow-ups, unsupported input, document replay and activity fencing. The local MCP drill observed one invocation across gateways and denial after withdrawal. Independent budget drills refused work at either ceiling. The lab measures lexical inputs and synthetic costs. |
| 4 · Browser and Studio | The served SDK builds a filter form, results table and token bars from step records. Chrome checked keyboard submission, failure recovery, reader isolation and conflicting writer revisions. The approved administration surface changes synthetic budgets only. |

## Scope and closure

The [code review](workspace49.md) closes both blockers and the major attachment defect. Independent QA closes the interrupted-response duplicate. [Security](../qa/workspace49-security.md) closes the session issue and approves the lab through `8bb8d9df`. Only documentation and captures changed after that revision. No unresolved major finding or waiver surfaced.

The [operator guide](../workspace-enterprise.md), [SDK 1.0.0 contract](../workspace-sdk.md), README and Unreleased changelog cover launch, rollback, limits and the approved same-origin API. Earlier launch modes have regression evidence. The diff adds application checks and no dependency or publication step. The qualification record includes local formatting, lint and type checks. Hosted CI, current advisory coverage and formal accessibility conformance remain unverified.

## Independent check at f36fbb6a

`git diff --check fea7e6c8..f36fbb6a` and `git status --short` produced no output before filing this audit. I inspected the Playwright author and budget captures in both themes at 1440, 1280, 640 and 360 CSS pixels. The test also checked horizontal fit at 200% CSS zoom.

```text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/workspace-enterprise.mjs
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
```
