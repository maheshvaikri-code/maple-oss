# Independent QA for Studio 28

**Focused QA verdict — PASS** for ccc40b1..f40385f on macOS, Python 3.12.16 and the repository Playwright with Chrome, 27 December 2026. Local disposable fixtures only. Full regression and security sign-off are separate.

## Execution evidence

The nine focused tests ran at f87f2a7. The only later changes affected campaign fixtures and their tests. Campaign tests and governance ran again at f40385f. Pytest also warned that asyncio_default_fixture_loop_scope is unset.

```text
$ python -m pytest --no-cov -q tests/test_studio_{distributed_connect,extensions,review}.py
============================== 9 passed in 0.12s ===============================
$ python -m pytest --no-cov -q tests/test_studio_campaign.py
============================== 2 passed in 1.04s ===============================
$ cd apps/maple-web
$ node tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
```

Additional checks at 298580f before the campaign fixture update ran with MAPLE_STUDIO_SHOTS set for governance.

```text
$ python -m tools.design_references
26 design references verified
$ node tests/studio-workbench.mjs
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

## Acceptance and edge cases

| Area | Executed checks and results |
| --- | --- |
| Registries | Host filtering excluded unsafe names and private metadata. Handlers stayed idle. Search and selection reached review readiness. 129 skills returned 128 plus truncation. |
| Distributed | Peer state changed after disable and revocation. No alias, destination or handler invocation surfaced. Wrong scope and malformed requests left the fixture unchanged. Four concurrent rotations produced one success. Author cancellation, disable, enable, rotate, revoke and replay checks passed. Reviewer writes returned 403. |
| Timeline | Exact workflow and UUID matched one Observe record, excluding other runs and workflows. The missing UUID returned null. The failed evaluation and successful Observe event appeared together. The fixture recheck covered idle polling, repeated idle failure and timeout propagation. |
| Routes and Builder | Checked duplicate and empty values, keyboard add/remove/undo, conditional and fork/join payloads, delayed stale response, interrupted validation and retry. Builder review was disabled initially and after editing a validated step. Escape returned focus to Prepare for review in both editors. |
| Proposal | Verified downloaded SHA-256 and definition name. Editing the version removed the download action. Direct checks confirmed changes to scope, policy, version or exact definition bytes change the digest. Crossing 65,535/65,536/65,537 bytes with 62/63/64 version characters accepted exactly the four combinations within both limits. |
| Display | Inspected light and dark screenshots of five views at desktop and narrow widths. Chrome reported no document width overflow at 1440, 1280, 640 or 360 pixels. Reduced motion was enabled. |

An isolated Chrome probe rejected the first registry and connector requests, pressed Enter on retry and returned null. The displayed messages were

```text
distributed No distributed manager configured for this workspace.
extensions No extension registries configured. Ask the workspace host to bind them.
```

## Zoom test limitation

The governance CSS zoom simulation can clip a fixed dialog. At 1280 × 720 with root CSS zoom 2, tabbing twice from Download proposal focused Prepare proposal with its bottom at 843.21875 px. A horizontal overflow assertion misses that. Using a 640 × 360 viewport with device scale factor 2 to simulate 200% browser zoom instead, the dialog scrolled 212 px and the focused button ended at 315.765625 px inside the 360 px viewport. Prefer a focus visibility assertion at the reduced viewport. Native browser zoom and a screen reader were not independently exercised.
