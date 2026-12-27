# Studio Operations retrospective • 2026-12-26

Class L, G0–G7, private synthetic development. [Final regression](../qa/studio-operations.md) took 311.36 seconds. One capped remote client and a separate local repeat exercised runtime outage and recovery. [Review](../reviews/studio-operations.md) returned two findings to implementation before acceptance.

## Keep

Test the complete incident lifecycle against a real ledger and the authenticated operator view. A real fixture caught reused event IDs across traces. Keep producer and event identity distinct from trace identity. Preserve strict JSON decoding for duplicate fields and tenant checks.

## Findings and prevention

- A pruned error disappeared from the selected rows. Aggregation returned zero, the forecast alone knew about the retention floor, the incident engine treated zero as recovery and the UI implied a complete window. Testing projection separately from incident transitions missed that sequence. The projection now supplies coverage and the monitor tests require complete clean evidence to clear the incident.
- A pending draft suppressed all periodic reads because the workspace refresh could overwrite edits. Operations shares the timer but updates a separate panel. A manual refresh test missed the timer guard. The native walk now waits for the automatic read with an unsent rule and checks the rule afterward. It also explicitly handles discard confirmation.
- One review browser runner remained open after assertions. Two independent clean exits support the functional result. Track runner teardown separately if it recurs. Keep exit status alongside printed browser results.

## Limits

A one-bit remote response cannot verify remote database recovery. A measured event rate cannot account for future ingestion bursts. Revisit workspace attribution before using shared ledgers. No doctrine change, waiver or production action.
