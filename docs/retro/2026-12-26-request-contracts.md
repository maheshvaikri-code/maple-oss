# Phase 3 retrospective · 2026-12-26

G0–G7 covered a local candidate. The independent project reviewer approved local G6 entry at 56850b0 after the qualification record was committed. [Results](../qa/request-contracts.md) and [release conditions](../releases/request-contracts.md) remain linked to the tested implementation.

## Keep

The same network corpus tested five listeners. State and admission checks exposed mistakes that checking only the HTTP status could miss. Independent review found an empty-command bypass before release.

## Corrected gaps

The initial corpus always sent a body matching the advertised length. This hid two branches. Optional commands returned before header validation, and rejected requests could wait indefinitely for a body a client never sent. The first implementation treated body presence and framing validity as one decision. The suite now separates those cases. Keep the absent, zero, short and withheld payload tests in tests/test_request_contracts.py and the required CI contract step.

## Follow-up

A successful full run did not establish identity drill repeatability. A fixed sample captured driver cleanup masking the expected SQLSTATE. Preserve that evidence for a separate drill fix. No changes to doctrine or to the drill's pass criteria.
