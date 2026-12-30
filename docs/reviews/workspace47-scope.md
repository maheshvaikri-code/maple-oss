# Phase 47 Workspace scope review

**G6 entry approved for the private, local synthetic preview only.** Project Reviewer, 2026-12-29, `706b6dd8..0e78e433`. No unresolved findings or scope waivers. This decision grants no merge, publication, deployment or production approval.

## Acceptance evidence

The [brief](../briefs/workspace47.md), [plan](../plans/workspace47.md) and [ADR 260](../adr/260-workspace-durability.md) agree on the following boundaries. I checked the changed files and assertions against the recorded runs in [qualification](../qa/workspace47.md) and [independent QA](../qa/workspace47-independent.md).

| Criterion | Evidence and decision |
| --- | --- |
| 1. Optional persistence | Pass. QA exercised ephemeral mode and two process kills. The new keys recovered pending wording and the completed receipt. Old keys failed. Storage tests cover unsafe files, corruption, locking and failed replacement. |
| 2. Linked questions and exact review | Pass. The capacity drill recovered 400 runs across 50 threads. Tests cover competing parents, original replay, reviewer history exclusion and blocked continuation after submission. Replays count as lookup attempts without advancing the revision. |
| 3. Tool events and recovery | Pass. HttpAgent 1.0.9 decoded two linked runs with handbook results and snapshots. Browser checks covered a truncated answer and lost acknowledgment with one approval. The original text endpoint remains covered. |
| 4. Metrics and walkthrough | Pass. HTTP assertions check authenticated aggregate counts and error cases. Separate browser roles exercised history, unsent edits, sign-out and restart. The [guide](../workspace.md) documents operator access to both keys and plaintext storage. |

## Scope and handoff

The 23 changed paths cover private tools, Workspace UI, browser and Python tests, guides, [changelog](../../CHANGELOG.md) and gate records. No public SDK, dependency, real delivery, identity or cloud changes. The [G4 review](workspace47.md) verified the sole wording fix. The [G5 security review](../qa/workspace47-security.md) approved local synthetic use. Only documentation and evidence changed after the reviewed build.

```text
$ git diff --quiet d5ed767b..0e78e433 -- apps tools tests && echo "Application, tools and tests unchanged"
Application, tools and tests unchanged
```

The tree was clean before filing this review. The range passed git diff --check. Qualification records local static checks, browser checks and the following repository result. I reviewed those runs without repeating them.

```text
7028 passed, 7 skipped, 5 subtests passed in 445.36s (0:07:25)
```

A second environment covered five skips. Two transport cases were inapplicable. Current advisory checks remain a hosted gate. The process-loss evidence makes no claim about power loss or distributed recovery.
