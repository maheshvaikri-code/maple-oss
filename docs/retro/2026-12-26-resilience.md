# Phase 6 retrospective · 2026-12-26

The local engineering pass covered request admission, retry scheduling, breaker isolation and shutdown. Review caught two issues before candidate sign-off. Integration caught a clock violation. The [work history](../qa/resilience.md) includes the failing runs.

## What to retain

Keep transport probes alongside unit tests. A real stalled connection exposed retained workers after close. A separate capacity exercise demonstrated the default timer limit with a single worker. Keep review independent of implementation.

## What to change

- The retry helper and executor had separate arithmetic. A cap before scaling allowed jitter and resource multipliers to exceed policy. Initial tests isolated the helper and missed the final queue deadline. Check the scheduled value whenever adding another strategy.
- The original body test observed disconnect on an unavailable route. Two paths produced the same external signal. Require positive evidence of the authenticated read path and assert no side effect.
- A monotonic clock met the abstract elapsed-time requirement but missed the repository's Windows precision rule. The focused set omitted the cross-module guard. Include tests/test_clock_discipline.py in the first local run for future timer changes.

Residual risks include blocked synchronous callbacks and loss of pending in-memory timers on stop. These require bounded downstream operations and application reconciliation. No doctrine change or production readiness claim.
