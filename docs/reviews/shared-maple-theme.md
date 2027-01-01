# G4 code review — shared MAPLE theme

**Code Reviewer · 2027-01-01 · PASS** for 75e578ae..62684ad9. No blocker, major or minor findings. This is the code review vote only.

Reviewed the [brief](../briefs/shared-maple-theme.md), DESIGN.md, implementation diff, tests, changelog and QA records for [public pages](../qa/theme-public.md), [network desks](../qa/theme-network.md) and [reports](../qa/theme-reports.md).

## Scope and findings

The diff keeps workflow scripts, extension permissions and network allowlists unchanged. Inline artwork preserves independent packaging. The report theme separates the wordmark from metric SVG styling and provides a print label. Team controls keep their IDs and native keyboard behavior. The tests compare logo paths to Studio, check Workspace asset digests and check each generated report for the logo, system theme and CSP. The palette guard checks token presence only, so browser checks remain important.

I inspected eight Chrome header captures of the team page using local intercepted assets, reduced motion, Tab and Enter in both themes. The focus outline and wordmark remained visible at 1280, 1440, 320 and 1280 with 200% CSS zoom. The action wrapped below the brand at 320. No horizontal overflow appeared. The team test used the signed-out state. The network and report QA notes describe 640px reflow approximations. Native browser zoom and screen readers remain unverified here.

## Independent execution

`git diff --check 75e578ae..62684ad9` returned no diagnostics. Output from `python3 -m tools.design_references` and `node tests/design-web.mjs` in apps/maple-web (Node command only) follows.

```text
26 design references verified
supplier-observe light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
widget light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
platform light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
enterprise light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
network light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
live light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
popup light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
```

The system interpreter could not rerun the Python guards or directly import the report test. I relied on the linked QA record for the report suite. G5 should confirm the complete brand guard in the project environment.

```text
/Library/Developer/CommandLineTools/usr/bin/python3: No module named pytest
ModuleNotFoundError: No module named 'cryptography'
```
