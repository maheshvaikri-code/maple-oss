# Time Travel · G6 entry audit · 30 December 2026

[ROLE: Project Reviewer] **Scope PASS for local synthetic preview** at bb2f9035, compared with c10b2f7c. Signed for entry into local G6 checks only. The [qualification report](../qa/time-travel.md) records changed-file checks. The release owner handles full-suite evidence and clean committed tree verification before closing [local G6](../releases/time-travel-preview.md). This review grants no external release or promotion approval.

## Acceptance evidence

Checked the [brief](../briefs/time-travel.md), [implementation contract](../plans/time-travel.md) and [ADR 265](../adr/265-time-travel.md) against the diff and the [independent QA evidence](../qa/time-travel-independent.md). Repeated the targeted suites at bb2f9035.

| Phase | Evidence supporting acceptance |
|---|---|
| 58 | Native fixture capture verifies completed tasks and independent approval. A fresh interpreter retrieves the saved descendant. |
| 59 | Replay returns detached frames with execution disabled. A damaged source blocks recapture while the saved frame remains readable. Journal corruption blocks reads. |
| 60 | Concurrent retries yield one child. Revision and request conflicts fail. Injecting an interruption after insertion rolls back the child and leaves its key reusable. |
| 61 | The boundary test exercises 448 combinations across Request and Offers. Nested Selection permits a model change while preserving the choice. |
| 62 | Wrong credentials, origin, foreign IDs, attempted authority overrides and live destinations fail. Each simulated child requires review. |
| 63 | Observe compares eligibility, Alder to Birch, $200 extra and three days saved. Detailed adds 40 tokens and 80,000 simulated nanoUSD. Replay adds zero new usage. |
| 64 | Chrome verifies keyboard interaction, stale recovery, lost reply retry and immediate replay. Inspected original and comparison screenshots across both themes at 1440, 1280, 640, 390, 320 and 200% CSS zoom. |
| 65 | Single-host PostgreSQL workers recover a lost claim. The journal retains one original and up to 32 descendants per tenant. Exact retry still works at capacity. The lab disposes of its cluster on exit. |

## Scope and record

The [G4 blocker](time-travel.md) was fixed at e74333a1. Changes since that review add tests and reports only. [Security](../qa/time-travel-security.md) approves the local trust boundary. No open major or blocking findings or requested waivers. The [guide](../time-travel.md), README and Unreleased changelog cover the opt-in Python API, authenticated debugger, simulation limits and rollback. No Core migration, dependency, browser SDK version change or extra delivery surface appeared in the diff. CI commands were added as planned. Hosted CI, current external advisory checks, remote hosts, long soak, live providers and real transactions remain outside this local verdict.

## Local output excerpts

~~~text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/time-travel.mjs
Time Travel · login, replay, stale recovery, exact retry, nested comparison, layouts and logout passed
$ python -m pytest -q -o addopts= -p no:cacheprovider tests/test_time_travel.py tests/test_travel_store.py tests/test_travel_scenario.py tests/test_gate_workflows.py tests/test_management_studio.py
59 passed in 9.56s
~~~

Pytest also reported the unset asyncio default fixture loop scope deprecation warning. The browser run used a temporary screenshot directory. The committed range passed git diff --check.
