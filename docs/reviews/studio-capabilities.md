# G4 review of Studio capabilities

Code Reviewer · 00bf9f0..5a6e408 · [Brief](../briefs/studio-capabilities.md) · [Plan](../plans/studio-capabilities.md)

**Return to build.** One major finding remains open.

**[MAJOR] tools/studio/studio.js, lines 932–936.** Refresh restores focus by array position and button text. When a registration or run moves, pressing Enter can open a different record. Repeated capability destinations also share button identifiers, and Clear filters loses focus. Use stable entity keys, preserve Clear filters by ID, and test insertion during polling.

I used repository Playwright with the PostgreSQL lab, focused the first Assigned runs button and prepended a registration to the next snapshot using route interception. After advancing the clock 31 seconds the focused row changed.

```text
before Atlas Agent Active supplier-screening@1 Assigned runs
after A-new-agent Agent Active supplier-screening@1 Assigned runs
```

The first browser launch lacked initdb. With the lab's PostgreSQL and Python binaries on PATH, `node apps/maple-web/tests/management-studio.mjs` printed

```text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```

Reviewed scope labels, snapshot bounds, filtered run selection, session clearing, static asset routing, and light and dark captures at 390, 1280, 1440 and 200% zoom. Git ignores website/ and tracks no files there. The coverage inventories and Studio release notes are outside the initial commit range.

## Superseding G4 decision at cb72cf5

**Pass.** The major finding is resolved. The renderer now uses escaped, stable keys for agents, runs and capabilities. It restores Clear filters by ID and falls back to the main region if a record disappears. The added regression exercises reordered agents and runs with Enter and checks Clear filters across polling.

I repeated the insertion experiment and ran `node apps/maple-web/tests/management-studio.mjs` against the local PostgreSQL lab. Both exited successfully.

```text
before Atlas Agent Active supplier-screening@1 Assigned runs
after Atlas Agent Active supplier-screening@1 Assigned runs
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```

## Final G4 decision at 1b3cdaa

**Pass.** The policy focus issue raised by security is resolved. Remove and Offboard move focus to main before rebuilding the rows. Refresh compares both the label and the key, scoped by subject for offboarding, proposal ID for inspection and policy version for grant or rule edits. The regression presses Enter on Offboard mira, verifies focus on main, presses Enter again and verifies that devon and rowan remain.

I reran `node apps/maple-web/tests/management-studio.mjs` with the local PostgreSQL lab.

```text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```
