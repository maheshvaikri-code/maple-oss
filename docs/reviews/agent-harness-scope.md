# Agent Harness scope review · 30 December 2026

**Project Reviewer signs G6 entry for local development only.** Reviewed `1621dd59..a10965b8` against the [brief](../briefs/agent-harness.md), [integration plan](../plans/agent-harness.md), [qualification plan](../plans/agent-harness-qualification.md) and [ADR 268](../adr/268-agent-harness.md). This decision covers trusted synthetic agents on one private POSIX host. It grants no merge, external release, deployment or production clearance.

| Brief criterion | Evidence supporting entry |
| --- | --- |
| 1. Host and bounded turns | [Independent QA](../qa/agent-harness-independent.md) phases 81–84 cover native execution, registry preservation, UTF-8 compaction, trace checks, hook refusal and fallback boundaries. The existing test harness and its CLI are unchanged. |
| 2. Supervision and approval | Phases 85–88 and 91 cover the fixed counter, reservations, revision races and identity boundaries. [Security recheck](../qa/agent-harness-security.md) and independent HTTP probes confirm runner output stays withheld through retries and denial. |
| 3. Restart, replay and fork | Phases 87–89 show the committed predecessor survived reopen, the interrupted claim retained 128 tokens and the branch inherited neither spend nor approval. |
| 4. Studio | Phase 90 and the post-fix Chrome run cover both themes, keyboard navigation, lost replies, stale state, reviewer inspection and approved replay. See the [reviewer capture](../qa/agent-harness-studio.png). |
| 5. Races and bounded load | Independent QA measured 48 sessions and 96 frames across eight workers in 0.226 seconds before the fix. [Final qualification](../qa/agent-harness.md) includes the corrected 16-session test and process-loss check. No throughput guarantee follows. |

The [G4 follow-up](agent-harness.md) closes disclosure and documentation findings. Security lifted its veto at `b8eb8875`. Subsequent package edits add attribution only. The [operator guide](../agent-harness.md), README links and [unreleased changelog](../../CHANGELOG.md) describe local scope. I found no outstanding local blocker, waiver or unapproved expansion. The provider factory preserves the default registry path.

I checked the revision range and reports. The tree was clean before this review and `git diff --check 1621dd59..a10965b8` emitted no diagnostics. Test counts come from the linked reports. Final qualification records formatting, lint, typing, security and wheel checks and reports

```text
7412 passed, 7 skipped, 5 subtests passed in 443.43s (0:07:23)
97 passed in 0.56s
122 passed, 101 subtests passed in 7.93s
```

The seven conditional broker and optional protobuf skips remain recorded. The separate Web Fleet Firefox blocker remains open. Physical devices and assistive technology were outside this verification.
