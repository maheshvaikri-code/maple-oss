# Phase 12 verification • 2026-12-26

Local qualification on Darwin arm64, Python 3.12.16, Node 24, Chrome, Playwright, PostgreSQL 17.12 and local NATS. Code baseline 824ab76, runtime candidate f73b308 and test-only update ac94dc8 on feat/management-studio. Synthetic identities only. Suites overlap, so their counts must not be added together.

## History

- dd2614f pinned 26 Markdown files. Independently checked Git blobs at the requested revisions and generated a new SHA-256 manifest. The previous private checksum list was unavailable.
- 644be78 recorded the [brief](../briefs/management-studio.md), [plan](../plans/management-studio.md) and [decision](../adr/230-management-studio.md).
- df09a90 added restricted database projections. 32ddbf0 and 2073c11 updated the existing browser surfaces. Playwright exposed supplier overflow at doubled zoom and a Bot launcher covering narrow content. Container sizing and in-flow placement corrected both.
- 7f3e70f integrated the HTTP boundary and Studio. 85cf50b wired browser suites into application checks. The initial full regression reported 5725 passing with seven conditional skips.
- G4 and G5 found unsafe integer rounding during policy review. The regression initially returned 200 instead of 422. f30433b blocks unsafe integers before submission or display, prevents idle login polling and synchronizes theme assertions to the actual update. The no-capture run had previously failed with light still active after switching to dark.
- f73b308 addressed an initial failure on button size, associated validation errors, checked six foreground/background pairs per theme and exercised focus return. Tall Chrome images on this host sometimes repeated earlier tiles despite a single header in the DOM. The Core and Web suites now capture successive viewports. Reviewed the [light](studio-light.png) and [dark](studio-dark.png) desktop captures, narrow reflow and selected content below the fold. Chrome still repeated the first pixels after some resizes. A gradient probe isolated an 87-pixel discrepancy in the headless macOS window. ac94dc8 pads the native window while retaining the emulated dimensions. The three suites passed both without screenshots and with 124 Web, 66 Core and 13 Studio images.

## Browser procedure

Use the [operator guide](../management-studio.md) to prepare Python and PostgreSQL. From apps/maple-web with Chrome installed, run the following. Set MAPLE_CORE_SHOTS and MAPLE_DESIGN_WEB_DIR to separate existing private directories and MAPLE_STUDIO_SHOTS to a third directory to save synthetic captures.

~~~sh
npm ci --ignore-scripts --no-audit --no-fund --engine-strict
npm test
node tests/design-core.mjs
node tests/design-web.mjs
node tests/management-studio.mjs
~~~

The matrix checks horizontal fit, keyboard focus, reduced motion and both themes. Studio also compares metric images across a navigation round trip, tests draft retention on conflict, independent decisions, stale rejection, aggregate export, loading, unavailable, retry and empty views. The views use real PostgreSQL records in the private lab. Controlled routes inject failures and emptiness. Some other UI checks use rendered fixtures. CSS zoom at 200% tests reflow. It cannot establish behavior in every browser's native zoom mode.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
index.html#token=sample light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
observe light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
operations light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
admin light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
console light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
supplier-observe light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
widget light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
platform light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
enterprise light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
network light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
live light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
popup light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
~~~

Additional keyboard walk using Tab and Enter only, with a private profile per role. Type the role key into the autofocus field, press Enter and visit the actions below in order. Verify visible focus before each activation, the subject in both dialog accessibility trees and the final absence of the subject. This was an automated keyboard walk, with no OS screen reader session or WCAG certification.

~~~text
Access policy keyboard pass
Offboard mira keyboard pass
Review draft keyboard pass
Submit proposal keyboard pass
Review inbox keyboard pass
Inspect keyboard pass
Approve keyboard pass
Confirm approval keyboard pass
Access policy keyboard pass
Keyboard only, two roles, both dialog accessibility trees, verified removal
~~~

The popup matrix exercised the packaged view without permissions. A separate extension test loaded the candidate build into a disposable Chromium 1228 profile on the existing loopback demo at port 4173 after comparing the served HTML against public/index.html.

~~~text
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
Chrome actions passed: trusted confirmation, stale and changed data, navigation, expiry, document replacement, gateway guard, denied, verified, ambiguous result, no resubmission.
~~~

## Test records

Selected output from targeted Python, durable, governance, CI workflow checks, application, Web, Designer, connected Bot, and package quality checks follows. The governance and durable runs preceded the final browser fixes. No changes to their runtime modules followed.

~~~text
10 passed in 0.68s
987 passed in 45.63s
85 passed in 0.86s
governance: 85 distinct passing tests
56 passed in 8.19s
96 passed in 3.95s
applications: 96 distinct passing tests
ℹ pass 105
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
Designer browser walk passed
Ran 94 tests in 1.734s
OK
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
All 235 files have proper license headers
All done! ✨ 🍰 ✨
235 files would be left unchanged.
0
Success: no issues found in 235 source files
CHECKS_OK
~~~

See [code review](../reviews/management-studio.md), [independent QA](management-studio-independent.md), [security](management-studio-security.md) and [privacy](management-studio-privacy.md). No external publication, production deployment, live advisory refresh or long soak was attempted.

## Final full regression

Ran `python -m pytest -q -o addopts= -rs --tb=short` with JUnit output in a clean archive of f73b308 using private PostgreSQL and NATS, including the harness drill. Only browser test files changed after this run began. All three affected browser suites were exercised separately at ac94dc8. Independent QA found no repeated header tiles in the 203 final captures.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5726 passed, 7 skipped, 5 subtests passed in 312.16s (0:05:12)
~~~
