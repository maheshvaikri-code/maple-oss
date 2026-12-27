# G4 code review — Management Studio

Code Reviewer · 2026-12-26 · `824ab76..85cf50b` with recheck at `f30433b`
Reviewed against the [brief](../briefs/management-studio.md), [plan](../plans/management-studio.md) and [ADR 230](../adr/230-management-studio.md).

## Findings

| Severity | Location | Finding and recommended change | Resolution |
|---|---|---|---|
| BLOCKER | `tools/studio/studio.js:118,352–357,735–759` | Phase 11 accepts up to 19 decimal digits for grant expiry. Parsing a JSON response as JavaScript numbers rounds 9007199254740993 to 9007199254740992. The reviewer sees a different value from the confirmed proposal. Cloning a policy also silently alters an untouched grant when editing another field. Preserve exact integers across the browser boundary or refuse unsafe policy integers before rendering or editing. Cover both snapshot and inspection with a regression at this boundary. | Fixed in `f30433b` |
| MINOR | `tools/studio/studio.js:140–142,190` | The timer submits an empty bearer credential every 30 seconds while the initial login page is idle. This shows a spurious access refusal and can move focus. Start polling only after a successful login and test an idle login page with a controlled clock. | Fixed in `f30433b` |

## Scope and evidence

Checked the loopback and credential boundaries, role checks, workspace-filtered projections, proposal confirmation, draft editing, offboarding, audit export, report styling and browser test coverage. The diff leaves the existing governance schema and public APIs intact. No changelog entry appears in this range. Include the internal console and design changes before release. Browser execution, screenshot inspection and full regression remain with the central verification run.

`git diff --check 824ab76..85cf50b` produced no output.

```text
$ python -m pytest -o addopts= -q tests/test_management_studio.py tests/durable/test_studio_data.py tests/test_design_references.py tests/test_gate_workflows.py
/tmp/maple-durable-1223/env/lib/python3.12/site-packages/pytest_asyncio/plugin.py:306: PytestDeprecationWarning: The configuration option "asyncio_default_fixture_loop_scope" is unset.
The event loop scope for asynchronous fixtures will default to the fixture scope. Future versions of pytest-asyncio will default the loop scope for asynchronous fixtures to "function" scope. Set the default fixture loop scope explicitly in order to avoid unexpected behavior in the future. Valid fixture loop scopes are: "function", "class", "module", "package", "session". Set it to "fixture-scope" to keep the current behavior.

  warnings.warn(PytestDeprecationWarning(_DEFAULT_FIXTURE_LOOP_SCOPE_UNSET))
...........                                                              [100%]
11 passed in 0.63s
```

## Recheck at `f30433b`

The HTTP handler now checks nested integers before dispatching requests and before serializing results. The new regression verifies status 422 for snapshot and inspection at 2⁵³ + 1 and status 200 for inspection at 2⁵³ − 1. The UI directs operators to the existing console outside that range.

The timer now returns before a request when the first authenticated snapshot is absent. Reviewed the new Playwright assertion that counts requests after advancing the login clock by 31 seconds. Browser execution remains part of G5.

`git diff --check 824ab76..f30433b` produced no output. The same targeted pytest command above returned the same deprecation warning followed by this output.

```text
............                                                             [100%]
12 passed in 0.61s
```

## Verdict

G4 passes at `f30433b`. Both findings from the original return to G3 are addressed. Proceed to G5.

## Final G4 sign-off at `f73b308`

Reviewed `f30433b..f73b308`. The viewport capture helper restores scroll position in a finally block. The browser matrix retains both themes and all three widths. The additional checks cover contrast pairs, visible button dimensions, navigation naming and keyboard focus restoration. The UI associates login and editor errors with inputs and expands button targets. No new findings. G4 passes through `f73b308`.

`git diff --check f30433b..f73b308` produced no output. Reran the targeted tests at `0fc7aae`, which adds only documentation and screenshots, including the changelog entry. The earlier pytest-asyncio warning recurred. Browser execution remains with G5.

```text
$ python -m pytest -o addopts= -q tests/test_management_studio.py tests/test_design_references.py tests/test_gate_workflows.py
.........                                                                [100%]
9 passed in 0.18s
```

## G4 addendum for `ac94dc8`

Pass. The macOS helper enlarges only undersized native Chrome windows during optional image capture and detaches the DevTools session in a finally block. Core and Web call it through the shared viewport helper. Studio calls it after the overflow assertion. The emulated dimensions, application code and existing assertions are unchanged. [Central QA](../qa/management-studio.md) records runs with and without captures and the independent check of all 203 images. I reviewed that evidence and did not repeat the browser runs.

`git diff --check ac94dc8^..ac94dc8` produced no output. Local supporting checks at the documentation-only follow-up `1bf4eec` returned the same pytest-asyncio warning and the following result.

```text
$ python -m pytest -o addopts= -q tests/test_gate_workflows.py tests/test_design_references.py
....                                                                     [100%]
4 passed in 0.04s
```
