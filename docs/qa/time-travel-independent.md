# Independent G5 QA · Time Travel

**QA verdict — PASS for the local synthetic preview at e74333a1.** Compared with c10b2f7c. Darwin arm64, Python 3.12.16, PostgreSQL 17.12, Node v24.24.0, repository Playwright with Chrome and local axe. The expanded test run included the two pending files subsequently committed as e74333a1. Verified their exact Git blobs (83eb3d38 and fcf1c70e) and repeated the browser check at that commit.

## Acceptance checks

| Phase | Executed evidence | Result |
|---|---|---|
| 58 | Captured real synthetic Durable tasks, recaptured and read a descendant draft in a new interpreter after worker shutdown | Pass |
| 59 | Replayed all four frames with step execution forbidden. Changed a detached result and rechecked storage. Rejected inconsistent selections, damaged source approval on capture and corrupt journal reads | Pass |
| 60 | Six simultaneous identical fork requests and two competing listeners. Reordered retry keys, changed intent, changed revision and injected suffix failure. Exactly one saved branch per intent, unchanged original | Pass |
| 61 | Nested model-only branch, changed agent and limits, no eligible offer, invalid boundary combinations | Pass |
| 62 | Rejected tenant override, wrong key, stale key, wrong origin, foreign IDs, live model, URL, purchase and approval fields. Branch review required. Browser monitored request destinations and secret leakage | Pass |
| 63 | Direct API comparison from Offers gave Alder to Birch, +$200 and −3 days. Detailed draft retained Birch and added 40 tokens and 80,000 simulated nanoUSD. Self-replay added zero tokens | Pass |
| 64 | Login denial, empty history, loading, stale recovery, keyboard focus, lost successful reply, exact retry, nested comparison, logout, reduced motion, palette assertions and axe. Inspected screenshot grids in both themes at 1440, 1280, 640, 390, 320 and 200% CSS zoom. No page overflow. SDK source unchanged | Pass |
| 65 | Forced worker loss and observed claim generations 1 and 2. Fresh reader and listener, 32 successive descendants, retry at capacity, rejected 33rd child, teardown | Pass |

## Regression and edge checks

An initial unittest invocation discovered no tests. Used pytest for these function-based suites. pytest-asyncio emitted a deprecation warning for unset default fixture loop scope.

~~~text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q --no-cov -p no:cacheprovider tests/test_{time_travel,travel_scenario,travel_store,gate_workflows,management_studio}.py
============================= 58 passed in 10.22s ==============================
$ node apps/maple-web/tests/time-travel.mjs
Time Travel · login, replay, stale recovery, exact retry, nested comparison, layouts and logout passed
~~~

An independent disposable-cluster probe exercised both endpoints and one unit on either side of each, replay indices −1 through 4, empty changes, Unicode agent, a 50,000-character model, zero budget and negative days. Invalid inputs left the original and eight valid children intact. Checked socket removal after exit.

~~~text
budget 100 10000 ±1 passed
days 1 30 ±1 passed
index and malformed cases passed
cluster disposed True
~~~

## Resolved regression

Created a speed and detailed branch after Offers, then a brief child after Selection. Immediately replayed Draft. Serving the cb329764 JavaScript in the expanded Playwright test reproduced this failure.

~~~text
The input did not match the regular expression /Draft replayed/. Input:

'History is stale or the request conflicts. Refresh history and check the branch limit.'
~~~

The e74333a1 browser test passed twice with the updated script. Object key order no longer invalidates replay. Altering one recorded offer price still raised the stale warning and retained the original display.

Separate security review owns security sign-off. This targeted pass excludes manual screen-reader verification, the full repository suite, hosted CI, multi-host testing, long soak and production effects.
