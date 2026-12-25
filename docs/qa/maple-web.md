# MAPLE Web · G5 QA

24 December 2026 · QA Engineer · Candidate `f18332d` · **Pass** for the local browser pilot. Security review and final branch hygiene are separate checks.

## Acceptance checks

| Brief | Executed check | Result |
|---|---|---|
| 1 | Node address, request and reply validation plus Chrome messages decoded in Python Core | Three real pairs accepted. Invalid and misdirected messages rejected. |
| 2 | Three Chrome workers, budget and delivery edits, ties, no match, abort, Node overload and failure tests | Winner changed from Northstar Supply to Apex Industrial with the relaxed delivery limit. A $3,800 budget produced no match. |
| 3 | Save, reload demo, restore, immediately rerun, clear, restore empty and reject malformed version | Restored the edited supplier only on request. Rerun cleared the restore prompt. Empty storage reported “No saved inputs in this browser.” |
| 4 | Inspect downloaded JSON, validate event fields in Node and replay browser events into a temporary Core ledger | Four events, no private supplier string, no duplicate inserts and no external requests observed. |
| 5 | Loopback server tests, Chrome Tab and Enter, 320, 390 and 1440 px layouts, README review | All form controls reachable. No document overflow at 320 or 390 px. Instructions cover startup, comparison and local verification. |

## Additional probes

An independent Node sweep exercised offer count, name length, price, budget and both day limits at −1, 0, 1, 2, maximum−1, maximum and maximum+1. Negative lengths mapped to empty input. Chrome rejected duplicate names ignoring case and focused the invalid field for a non-ASCII name. A 64-character name fit the 320 px document. The one-cent offer matched an exact one-cent budget.

```text
Boundary probes passed 42
[ 'Enter a unique supplier name.', 'name1', 320, 320 ]
[ 'Use a name with printable ASCII characters.', 'name0', 320, 320 ]
[ undefined, 'run', 320, 320 ]
$0.01  ·  5 days Lowest eligible price. Exactly on budget.
export budget maxDays name0 price0 days0 approved0 name1 price1 days1 approved1 name2 price2 days2 approved2 run save restore clear
```

Chrome rejected deadlines of 0 and 30,001 ms before dispatch. At 1 and 2 ms the comparisons timed out. At 29,999 and 30,000 ms they completed.

## Regression evidence

The added immediate rerun test failed on the earlier build after restoring a saved no-match input. It still displayed “Inputs restored. Run comparison to refresh results.” after completion. Commit `f18332d` clears that message at run start. The updated Chrome test passed twice.

From `apps/maple-web` with the compiled candidate, Node v24.24.0 and local Chrome, the output of `node --test tests/*.test.mjs` ended with

```text
ℹ tests 22
ℹ suites 0
ℹ pass 22
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 64.27
```

`PYTHON=/tmp/maple-durable-1223/env/bin/python node tests/browser.mjs` printed

```text
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
```

Browser coverage used headless Chrome with simulated viewport widths. Physical devices, other engines and assistive technology were outside this check.
