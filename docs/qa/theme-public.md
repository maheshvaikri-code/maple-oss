# Public Web and extension theme verification

Ran `python3 -m tools.design_references` from the repository root, then `npm run extension`, `node tests/browser.mjs`, `node tests/design-core.mjs` and `node tests/design-web.mjs` in `apps/maple-web`. Selected output follows.

```text
26 design references verified
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
supplier-observe light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
widget light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
platform light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
enterprise light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
popup light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
```

Inspected Chrome capture sheets in both themes at all four settings. Rebuilt and repeated Web checks after specifying the popup placeholder color and the workflow desk’s selected Observe row fill. The packaged popup ran with simulated tab APIs. No extension installation or permission changes. The Web suite exercised real local workers, keyboard focus return, scorecard loading, failed access, retry and empty results with synthetic scorecard data.

A local Playwright probe sampled enabled text and control values at 1280px, compositing translucent backgrounds over their ancestors. Columns show surface, theme, sampled count, minimum contrast ratio and findings below 4.5 to 1.

```text
supplier-observe light 93 5.28 []
supplier-observe dark 93 5.28 []
widget light 103 5.28 []
widget dark 103 5.28 []
platform light 57 5.49 []
platform dark 57 5.49 []
enterprise light 49 5.49 []
enterprise dark 49 5.49 []
popup light 15 5.49 []
popup dark 15 5.49 []
```

This sample excludes disabled controls and pseudo-elements. Screen reader testing remains unverified.
