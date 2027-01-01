# Managed agents G4 review

Code Reviewer · 2026-12-31 · c681ef1e..0a71cec6, rechecked at 3d23e1f9

Reviewed against the [brief](../briefs/studio-managed-agents.md) and [plan](../plans/studio-managed-agents.md).

## Findings

**MAJOR · resolved in 3d23e1f9 · tools/studio/studio.js lines 1306–1316.** At 0a71cec6 selecting Agents again discarded a definition in progress. The page dispatcher called render without checking data-dirty. The fix now checks for pending writes and confirms discard before changing routes.

I used the browser test's login and setup through filling Desk, then called open(p) again, waited for New agent and counted the managed name inputs. Chrome dismissed dialogs by default.

```text
Managed name inputs after reselecting Agents: 0
```

## Scope and checks

Reviewed the local HTTP attachment, role and revision checks, budget, bounded sessions, managed deployment slots, release capacity, revision history, reviewer output redaction, and integration with the shared draft and registry. Inspected 24 Chrome screenshots of configuration, decision and running views in both themes at 1440, 1280, 390 and 1280 at 200% zoom. At 200% only the top of the panel is visible in these captures.

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -o addopts='' -q tests/test_studio_{fleet_http,fleet_runtime,managed_fleet}.py
..................................                                       [100%]
34 passed in 0.17s
$ node tests/studio-managed-agents.mjs
Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow
```

The browser command ran from apps/maple-web with MAPLE_FLEET_SHOTS set to a temporary directory. Pytest also emitted a fixture loop scope deprecation warning.

## Recheck at 3d23e1f9

The Chrome command above passed again with new assertions for cancelling discard and navigating during a delayed test response. The test verified that Agents stayed mounted until the response arrived. I inspected the new 24 screenshots and repeated the original reproduction, then accepted a discard to navigate away.

```text
Managed name inputs after reselecting Agents: 1
Preserved name: Desk
After accepting discard: Overview
```

## Verdict

G4 passed. No open findings.
