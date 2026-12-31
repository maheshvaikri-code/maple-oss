# Workflow Time Travel scope review

Project Reviewer · 2026-12-30 · `b32fb75f..563d387c`

**Conditional pass for the trusted local preview.** G6 entry for that preview requires a green repository regression recorded in the [qualification report](../qa/workflow-time-travel.md). The parent verifier owns that run, package checks and live synthetic Qwen evidence. This audit uses the independent reports and grants no external release or production approval.

## Evidence against the [brief](../briefs/workflow-time-travel.md)

| Criterion | Evidence and boundary |
| --- | --- |
| 1. Workflow branching | [Independent QA](../qa/workflow-time-travel-independent.md) ran pricing and quote, replayed all four quote frames and resumed child runs. [G4](workflow-time-travel.md) confirmed the second fork now preserves its route. Nested progress is retained at parent boundaries. |
| 2. Model selection | Independent QA verified approved substitution, rejection and a single request across retries including HTTP 503. These checks used test doubles. |
| 3. Shared journal | Independent processes raced on verified loopback TLS and a fresh reader reopened the journal. QA covered conflicting reservations, pending keys and tenant isolation. Live cross-host validation is explicitly deferred in the [approved plan](../plans/workflow-time-travel.md). |
| 4. Historical import | [Security](../qa/workflow-time-travel-security.md) and QA verified inspection-only records and rejection of invalid parallel histories after repair. Source authentication and field review remain with the trusted exporter. |
| 5. Lifecycle | QA exercised age, holds, archive visibility, restore, concurrent sweeps, evidence damage and rollback. Archive preserves descendants and consumes storage. |
| 6. Comparison | The qualification report includes a versioned LangGraph example, observed output and a MAPLE reference test. Claims are limited to demonstrated behavior. |

## Scope and gate record

The [guide](../workflow-time-travel.md), README, changelog, [ADR 266](../adr/266-workflow-time-travel.md), brief, plan and verification reports document this opt-in API. One implementation detail extends beyond the planned source directory. Native Workflow records registered children privately for nested execution checks. The applications gate and its contract test add coverage. No unrelated feature, browser change or dependency addition appeared in the reviewed range.

The G4 blocker and major finding, QA-1 and security M1 were closed at `563d387c`. Independent QA recorded `86 passed in 7.66s`. Security sign-off covers the synthetic lab only. Track the separate dependency advisory audit before release. Final evidence filing and clean-tree verification belong to the integrating reviewer.

```text
$ git diff --shortstat b32fb75f..563d387c
 22 files changed, 2823 insertions(+), 5 deletions(-)
```

The [corrected regression](../qa/workflow-time-travel.md#full-python-regression) completed with 7,313 passes, seven skips and no failures. The local preview condition is satisfied. Live multi-host use and publication remain outside this decision.
