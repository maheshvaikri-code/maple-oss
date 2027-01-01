# Studio integration scope review · 2027-01-01

**Project Reviewer · PASS for source integration** of `b32fb75f..ca035c2a`. The owner requested pushing and merging all outstanding branches. I found no missing branch content or unrelated change requiring separate approval. Hosted checks and the final remote update remain with the Release Manager.

## Branch coverage

Local Git evidence against the available tracking refs follows.

```text
$ git rev-list --left-right --count b32fb75f...ca035c2a
0	216
$ git for-each-ref --format='%(refname:short)' --merged=ca035c2a --no-merged=b32fb75f refs/heads
feat/agent-harness-81-92
feat/agents-113-126
feat/studio-127-150
feat/web-enterprise-66-80
feat/web-network-93-112
feat/workflow-time-travel
```

All local tips matched their origin tracking refs. The three remote-only branches were ancestors of the candidate. Of the 22 local branches outside its ancestry, 16 matched main trees exactly via `git diff --quiet` against the 15 squash commits for PRs 35–49. Both enterprise inventory names matched PR 35. The other six Workspace tips passed `git merge-base --is-ancestor` against feat/time-travel, whose tree matched PR 48 at `4156b6a4`. See the [Workspace verdict](../merges/workspace-time-travel.md). Replaying those branches would duplicate accepted work.

## Acceptance and limits

The range includes CHANGELOG.md, briefs, plans, tests and operator documentation. The [operations brief](../briefs/production-operations.md) and [plan](../plans/production-operations.md) map to [six independent acceptance checks](../qa/production-operations-independent.md) and [browser and regression evidence](../qa/production-operations.md). I reviewed the integrated [code](studio-integration-code.md), [security](../qa/studio-integration-security.md) and [QA](../qa/studio-integration.md) decisions. No outstanding source blocker or waiver identified. `git diff --check b32fb75f..ca035c2a` exited 0. This vote covers source only. Browser qualification gaps and live site verification remain open before release.

**PASS for source integration at `ef8dbbd6`.** The Designer dialog cleanup stays within regression repair scope, with changelog coverage and browser assertions for both Escape and Close that retain the seven draft nodes.

**PASS for source integration at `f4548688`.** Enabling graph cold restores in disposable PostgreSQL CI preserves mandatory evidence checks. Local `tests/durable/test_assurance_gate.py` result was `18 passed in 0.04s`.

**PASS for source integration at `89a0095e..2313a932`.** The requested Designer branding correction extends Studio’s palette to this editor. I inspected fresh light and dark Chrome captures at 390, 640, 1280 and 1440 pixels and confirmed the knot, wordmark, charcoal header and red-orange Save action. `Designer browser walk passed`. Both revised Studio test labels match `tools/studio/studio.js` exactly. DESIGN.md still describes the palette exception as Studio and Workspace only.

**PASS for source integration at `9c0047d6..42e2f02e`.** Studio rejects unsupported hosts before private storage writes as authorized. POSIX tests retain real storage and the graph request test checks both the exact limit and oversized headers. On macOS with PostgreSQL available, the graph boundary case, exercises, workflow library, bindings and agent context tests reported `53 passed in 1.06s`. Native Windows verification remains with CI.

**PASS for source integration at `767e8bd7`.** Fleet’s delayed refresh regression verifies that the replacement run button stays disabled until detail retrieval finishes and then re-enables. Existing review and retry checks remain. Inspected the fresh Chrome captures. Local Playwright reported `chromium fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts`.

**PASS for source integration at `2d30339f`.** The graph lab keeps run progress and reviewer decision IDs in one snapshot without changing permissions. The concurrent approval regression checks the pending ID, rejects duplicate approval and verifies completion clears the ID. Local PostgreSQL run of `tests/test_graph_delivery_service.py` reported `3 passed in 1.66s`.
