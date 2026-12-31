# G5 independent QA · Web Network

QA Engineer · 2026-12-30 · 3167c3c8..a0b96fadbe66ffa0e5d4b70265dbddfb83a45c35

**Scoped functional checks passed.** Two minor findings below. This covers the private lab on Darwin, Python 3.12.16 and local Chrome using the existing dist and repository Playwright. Full regression, security and release decisions are separate.

| Phase | Executed checks | Outcome |
|---|---|---|
| 93, 95, 102, 104 | Direct network tests and Continuity Chrome. Invalid graphs, 64/65 nodes, 4096/4097 characters, 65536/65537 tokens, timeout bounds, corrupt storage, hooks, interrupted claims, concurrent writes and isolated scopes | Passed. Valid 64-node graph completed. Invalid graphs left no rows. |
| 96–101, 105 | HTTP and Relay suites plus Chrome runner and peer. Reused code, lost submit reply, domain refusal, peer expiry, reassignment, stale acknowledgments and claim races | Passed. Original UUID reused, one offer, unauthorized peer rejected. |
| 94, 103, 106–109, 111 | Harness and Connect fixture, restart and denial, bad fixture, wrong role, expired session, foreign tenant, pause, rollback, replay, linked branch, Observe export | Passed. Three frames withheld before approval. Release 2 stayed pinned and the new branch used release 1. Export trace matched job ID. |
| 110 | Chrome sign-in and sign-out focus, keyboard actions, reduced motion, loading, stale response, retry, empty, offline and populated states | Passed. Inspected both themes at 1280, 1440 and 375 CSS pixels plus 640 CSS pixels at 2× scale to simulate 200% zoom. |
| 112 | Four worker threads, 16 distinct synthetic completions, paired lookup events and SQLite integrity check | Passed. Assertions covered 16 passes, 32 lookup rows and integrity result ok. This establishes no production capacity. |

## Commands and observed output

From the repository root with PYTHONPATH="$PWD:$PWD/apps/maple-web" and MAPLE_MESH_SHOTS pointing to a private temporary directory for Chrome.

```text
$ .venv/bin/python -m tools.design_references
26 design references verified
$ .venv/bin/python apps/maple-web/mesh_lab.py --check
Mesh Chrome passed · offline resume, lost reply, independent approval, rollback, replay, branch, export and layouts
$ node apps/maple-web/tests/continuity.mjs
Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state
$ .venv/bin/python -m pytest -q apps/maple-web/tests/{test_mesh_lab,test_network_relay}.py
============================= 25 passed in 10.26s ==============================
$ (cd apps/maple-web && node --test tests/network.test.mjs)
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
```

Pytest emitted a deprecation warning for unset asyncio_default_fixture_loop_scope.

## Additional Chrome probe and findings

Created a serial access run offline, advanced once, closed the tab, reconnected to the same active lab and opened a fresh tab in the same browser context. A fresh grant restored the identical run ID. Disconnected again for two advances, then reconnected and tried syncing without a peer. Checked document width at 320, 375, 600, 601, 768, 960, 961, 1024, 1280 and 1440 CSS pixels.

```text
Restored: route · access
policy · pending
handoff · pending
Offline: route · access
policy · allowed
handoff · access
Widths 320–1440, no page overflow
Without peer: Network state changed. Refresh before retrying.
```

1. Minor recovery copy issue. No matching peer produces the generic conflict message above. Refresh alone cannot supply a missing registration. Saved run identity survived. Recommend mentioning peer registration on submit conflict.
2. Minor screenshot issue. The default CDP capture sometimes includes a right gutter and clips the bottom action at 375 CSS pixels. Repeated the same mesh driver in memory with Playwright fullPage capture and inspected the complete narrow pages including branch and review actions. The original zoom capture showed the full reflow at 640 CSS pixels.

No source changes. No live federation, background service, cold offline login, screen reader or production load qualification.

## G5 recheck · 06a32b1d7a94cec6046c649d029f0b9de4b0b73b

**Scoped QA pass. Both previous findings closed.** Repeated the above commands with a fresh screenshot directory, adding `-o addopts=` to the scoped pytest command. The asyncio warning remains.

```text
26 design references verified
Mesh Chrome passed · offline resume, lost reply, independent approval, rollback, replay, branch, export and layouts
Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state
26 passed in 0.55s
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
```

Reproduced the same fresh-tab access scenario. The run ID survived and the updated message identified the next action. The mesh test checks this message before registering the peer and retrying.

```text
Widths 320–1440, no page overflow
Without peer: Handoff not accepted. Check that a peer is registered for this topic, then retry sync.
```

Inspected 11 fresh images from the unmodified Chrome driver. Dimension assertions passed. The narrow branch and reviewer controls are fully captured, with no extra gutter. The reviewer saw the distinct third frame “Both records match the delivery handbook. No action was sent.” The runner remained gated until approval.

Separately exercised the verification function against canonical article and policy pairs, then changed article casing, changed policy punctuation, reversed order, omitted the policy and appended a newline. The suite also rejects an incorrect word count.

```text
Review delivery accepted canonical pair, rejected 5 altered histories
Review billing accepted canonical pair, rejected 5 altered histories
Review access accepted canonical pair, rejected 5 altered histories
```
