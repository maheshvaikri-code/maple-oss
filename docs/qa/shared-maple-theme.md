# Shared MAPLE theme · independent G5 QA

**Pass for the scoped theme change** on 62684ad97b38b294ba3ed29a9ba448af2c795408 against 75e578ae, 2027-01-01. [Security review](shared-maple-theme-security.md) is separate.

## Acceptance checks

- Compared packaged artwork and palette with Studio, including standalone Designer and Workspace PNG hashes. Tested all four generated reports for embedded artwork, system theme and restrictive default content policy. See [report interaction checks](theme-reports.md) for the separate rendering, failure and retry exercise.
- Inspected a contact sheet of 62 fresh Chrome first views. Seven Web surfaces including the popup and both network desks had light and dark views at 1280, 1440, 375 and 1280 with 200% CSS zoom. The six remaining views covered Workspace review and Studio team activity, including theme switching, mobile and zoom. No visible brand, overlap or reflow defect in these views. The Web suite checked keyboard focus, reduced motion, overflow and clipping.
- Exercised real local workers, cancellation, empty results, replay, network denial, modified client rejection, two concurrent edits, approval sync, receipt equality, tenant separation and logout. No product failure observed. Starting the team lab inside apps/maple-web caused `ModuleNotFoundError: No module named 'tools'` because the child starts with a restricted environment. Running from the checkout root resolved the import.
- Scope excludes screen readers, native browser zoom, installed extension permissions, optional Qwen and the full repository suite. The popup used simulated browser APIs. The Designer check here covers packaged assets.

## Selected local output

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -o addopts= -q tests/test_interface_brand.py tests/test_report_theme.py tests/connect/test_{admin_dashboard,console_ui}.py tests/observe/test_dashboard.py tests/operations/test_health_report.py
...............................................                          [100%]
47 passed in 0.07s
$ node apps/maple-web/tests/workspace-team.mjs
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
$ cd apps/maple-web
$ node tests/design-web.mjs
supplier-observe light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
widget light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
platform light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
enterprise light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
network light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
live light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
popup light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
$ node tests/browser.mjs && node tests/networks.mjs && node tests/live.mjs
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Browser supervisor passed: fixture inference 3 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
TLS checks passed: exact hosts, origin, MIME, MCP session order, peer replay refusal and protected stream.
Local HTTPS passed: three origins, consent and denial, signed peer, real MCP session, mobile width, reset.
Modified client rejected before service start.
Qualified local HTTPS manifest SHA-256 badc884ff7a78c957da2954f86e1f4f3fa0d05fa4102e0b0d7328f5aa4c73771 Qwen disabled
```
