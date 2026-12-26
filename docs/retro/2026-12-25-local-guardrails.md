# Retrospective · 2026-12-25 · Local guardrails

The [Phases 2–4 brief](../briefs/local-guardrails.md) was implemented on a separate local branch. Three workers used frozen interfaces. Fresh reviewers stopped the first candidate before publication. [Verification history](../qa/local-guardrails.md) records the corrections.

## Findings

- The original amendment check covered a single graph. A parent and child have distinct checkpoints. Stable execution keys alone could resolve an old child even when its mapped input changed. Retain the nested amendment test in the invoice suite.
- Copying the policy input left a separate mutable object shared by handlers. Snapshot at ingress and isolate each handler. Retain the sibling mutation test in workflow coverage.
- The retry batch saved its own newer checkpoint, then the pause handler used the old version. Preserve ownership at the handoff and compare versions on every write.
- The same counter expression ran both before and after updating history. Keep a two-visit loop test for checkpoint policies alongside node-entry coverage.

The next distributed phase needs independent worker ownership, policy revalidation, durable approval consumption, migration and ambiguous-effect tests. Local single-owner checks establish none of these distributed properties. No production promotion, deployment or long soak was attempted.
