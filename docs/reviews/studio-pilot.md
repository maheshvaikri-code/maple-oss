# G4 review of the Studio pilot

Code Reviewer · 2026-12-29 · `56e6015f..32b0a88d`
[Brief](../briefs/studio-pilot.md) · [Plan](../plans/studio-pilot.md) · [ADR 256](../adr/256-studio-pilot.md)

**Pass to G5.** No blocker, major, minor or nit findings.

- The queue keeps selection local to the mount. Back restores focus by digest when visible. Unresolved details bypass both date rendering and action creation. The server permits stale withdrawal and the UI preserves that path.
- Separate browser contexts verify the prepared digest and role controls. The test consumes a successful approval response before dropping it, checks disabled controls and an empty key, then reconciles both queues and the complete private receipt objects. The ordered browser write list catches replay.
- The existing required application step runs the pilot with UI checks. The diff leaves authority, API, persistence and dependencies unchanged. The runbook distinguishes execution, evidence and recovery.
- I inspected the queue and unresolved panel captures in both themes at 1440, 1280, 1280 with 200% CSS zoom and 360 pixels. Decision and execution labels stayed distinct and the narrow digest wrapped. The stale and unresolved fixtures exercise rendering. They do not induce a filesystem failure. The execution count comes from the final records and the guarded single dispatch path, without independent runtime instrumentation.

## Local evidence

Selected output from my focused runs follows. Pytest also emitted a deprecation warning for the unset asyncio fixture loop scope.

~~~text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q -o addopts= tests/test_studio_pilot.py
.                                                                        [100%]
1 passed in 0.02s
$ node apps/maple-web/tests/studio-pilot.mjs --ui
queue light minimum badge contrast 5.77
queue dark minimum badge contrast 6.39
Pilot keyboard filter passed.
Pilot focus return passed.
Pilot failed and empty reads passed.
unresolved light minimum badge contrast 6.33
unresolved dark minimum badge contrast 8.57
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
~~~
