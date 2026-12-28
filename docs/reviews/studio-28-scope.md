# Studio 28 scope review

Project Reviewer · 27 December 2026 · `ccc40b1..619ac10`

**Approved for local integration on scope.** The [brief](../briefs/studio-28.md), [plan](../plans/studio-28.md) and [ADR 246](../adr/246-studio-28.md) agree with the delivered capabilities. **G6 release entry remains open.** The [local QA record](../qa/studio-28.md) was filed at `619ac10`. The working tree includes unrelated README and assets changes. Verify a clean integration tree separately. No publication, production change or enterprise promotion is authorized.

## Acceptance evidence

I checked the change inventory and private entry points against the plan. The results below come from [independent QA](../qa/studio-28-independent.md), [security review](../qa/studio-28-security.md), [code review](studio-28.md) and the local QA record. I did not rerun the suites.

| Promise | Evidence and limits |
| --- | --- |
| Inspect skills, hooks and versioned plugins | Extensions filters host registry metadata, caps lists and keeps selection temporary. QA verified unsafe metadata filtering, truncation and idle handlers. The expanded browser test exercises a missing approval hook and keyboard correction. Hook declarations alone cannot prove runtime enforcement. |
| Inspect distributed state and rehearse credential changes | Distributed exposes a report on the real binding. Only the disposable fixture implements changes. QA exercised all four approved actions, cancellation, replay, competing rotations, wrong scope and denied writes. Security checked managed sessions and revoked access. Hosts must isolate each workspace's backing resources. |
| Trace execution and evaluation by run | QA matched the failed evaluation to successful execution telemetry, excluded unrelated workflows and runs and verified that a foreign workspace never reached the ledger. The browser test also delays a reply across an input change and exercises read failures. |
| Author conditional and parallel paths | Routes checks names and paths, supports keyboard editing and validates both graph modes. QA covered stale replies, interrupted validation and retry. Builder and Routes both require validation before review. |
| Export exact versioned proposals | QA checked the downloaded digest, size limits and sensitivity to definition bytes, scope, policy and version. Edits invalidate prior results. The export grants no approval or deployment authority. |
| Handle missing evidence and constrained layouts | QA exercised unavailable bindings, retries, focus return and both themes down to 360 px. The clipped dialog regression now checks focused controls at 200% CSS zoom. Native zoom and screen reader behavior remain unverified. |

## Scope and closure

The campaign fixture correction supports the planned two-worker verification. It preserves failure on repeated idle claims and exceptions. The new workflow step runs the governance suite. Neither expands product authority. The [operator guide](../studio-governance.md), coverage inventory, README and Unreleased changelog describe the new surfaces. No new dependency, public SDK change, live provider call, production write, browser-selected handler or uncertain-effect resolution was identified.

G4 and independent G5 evidence cover runtime changes through `da1050c`. The reported blocker and major finding were closed. The later changes add test coverage and review records only. Local QA records the expanded governance run. The repository regression began at `ff4330d`. The later Studio run covered 494 tests through `da1050c`, including the authorization fix. These runs overlap. The seven skips concern broker capabilities and missing protobuf. The repository result recorded by QA was

```text
6268 passed, 7 skipped, 5 subtests passed in 376.61s (0:06:16)
```

The dependency audits used cached data. Hosted CI and external release checks remain outside this verdict.

```text
$ git diff --name-only da1050c..5ed385e
apps/maple-web/tests/studio-governance.mjs
docs/qa/studio-28-independent.md
docs/qa/studio-28-security.md
docs/reviews/studio-28.md
```
