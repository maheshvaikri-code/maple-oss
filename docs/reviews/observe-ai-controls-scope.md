# Observe AI controls · independent G6 scope review

**PASS for G6 scope entry at `0ee073e9`** · Project Reviewer · 2026-12-28

I compared `9a816e59..0ee073e9` with the [brief](../briefs/observe-ai-controls.md), [plan](../plans/observe-ai-controls.md) and [ADR 250](../adr/250-observe-ai-controls.md). No outstanding scope findings or waivers. This sign-off covers the private, offline source change. The release manager still needs final regression, lint and type evidence, a filed unanimous council verdict, a clean committed tree and green hosted checks including dependency audit before merge.

| Acceptance criterion | Evidence |
| --- | --- |
| Reserve once before dispatch, preserve unknown costs and settle exact usage once | [Independent QA](../qa/observe-ai-controls-independent.md) recorded one admission from two workers, 20 held on reopen and 19 spent after settlement. Its abrupt-exit probe retained the hold, rejected duplicate dispatch, counted an overage once and blocked further admission. |
| Compare complete, independently declared cases and reject hidden regressions | The offline trial rejected one 900 basis point drop despite a higher mean. QA exercised the 10,000 case limit. The quality suite covers missing evidence, duplicate identities, foreign events, substituted traces, failed statuses and exact costs. |
| Authenticate signed exports and report only aggregate decisions | The planned source tool uses existing Observe ingestion, binds event IDs to independently configured case and release values and rejects unexpected evidence. QA exercised 500 signed cases and rejection at 501. The [operator guide](../observe-ai-controls.md) explains exit codes, trusted inputs and reconciliation. |
| Keep existing APIs, pricing and authority intact | The only package changes are private modules. Existing exports, provider adapters, pricing, dependencies and wire format are unchanged. Neither tool dispatches to a provider or deploys. README, Observe docs, phase notes, CI and the unreleased changelog cover the work. |

The [code review](observe-ai-controls.md) and [security review](../qa/observe-ai-controls-security.md) close the damaged settlement finding. QA verified the subsequent identity repair on pending and settled requests. Its final focused result was `89 passed in 0.62s`. These checks address accidental damage in trusted local storage. Provider reconciliation, customer calibration, continuous soak, publication and deployment remain outside this decision.

Local scope check produced the following output. `git diff --check 9a816e59..0ee073e9` emitted no output.

~~~text
$ git diff --name-only 9a816e59..0ee073e9 -- maple
maple/observe/_quality.py
maple/observe/_spend.py
~~~
