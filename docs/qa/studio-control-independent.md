# Independent Studio Control Center verification

QA Engineer • 2026-12-27 • synthetic local lab • Python 3.12.16 on macOS

**Focused QA passed.** The base was `e4f90a9`. The native Control Center walk and Python suite ran against `e69fbaf`. I repeated the Python suite twice on `8269020` after the SQLite version guard and typing change. The release regression, screenshot review and separate security verdict remain with their respective owners.

## Acceptance checks

| Brief | Executed evidence | Result |
| --- | --- | --- |
| 1 | Store tests reopened the journal, checked scope, concurrent recording and approval, bounded retention and refused malformed records. | Pass |
| 2 | Metrics and store tests exercised warning thresholds, repeated observations, reminders and recovery. The native walk downloaded JSON and checked unique IDs and an east error notification. | Pass |
| 3 | Metrics tests covered missing observations, exact signed budget and SLO/SLA comparisons. | Pass |
| 4 | Metrics tests covered partial usage, integer precision, duplicate minutes and a 1,440-minute window spanning 25 UTC hours. | Pass |
| 5 | HTTP and store tests covered read-only and revoked access, same-member decisions, expiry, replay, rejection, concurrent approval, invalidated incidents and critical bypass. The native walk used separate accounts. | Pass |
| 6 | The native walk covered east and west, stale west at 120,001 ms, fresh east, keyboard and focus return, 503 and retry, approval, light and dark themes, narrow layouts and zoom. | Pass |

## Execution evidence

`python -m pytest --no-cov -q tests/test_studio_control*.py` on `e69fbaf` and then `8269020` twice, with summary lines from each run below. Pytest also warned about an unset asyncio fixture loop scope.

```text
tests/test_studio_control.py ....                                        [  8%]
tests/test_studio_control_metrics.py ...................                 [ 47%]
tests/test_studio_control_store.py .........................             [100%]

============================== 48 passed in 1.07s ==============================
============================== 48 passed in 1.18s ==============================
============================== 48 passed in 1.12s ==============================
```

The focused Playwright run used the native lab setup through `walkControl` and the cleanup block of `studio-directory.mjs`, piped to Node in module mode from the tests directory. Exit code 0.

```text
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
```

A supplemental in-memory browser probe during the journal revisions aged the west observation on the first sample only, checked the stale label, requested a pause and rejected it as reviewer. The first probe incorrectly tried to age command replies too and raised a TypeError in the probe. Restricting the override to one sample produced the following output and exit code 0.

```text
Request pause pending true muted_until 0
Reject pending false muted_until 0
Stale peer and reviewer rejection passed.
```

No open product defects found in these checks. Browser coverage used Chrome and synthetic local accounts. No external delivery or production behavior was tested.

An earlier broader run of `node apps/maple-web/tests/studio-directory.mjs --native` started on `d285c86` printed success messages for all walks but Node remained open after lab shutdown. I interrupted that run (exit 130) and excluded it from pass evidence. The focused browser run above exited normally.
