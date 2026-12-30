# Workspace 51–57 G4 recheck

Code Reviewer · 2026-12-30 · `bee59728` and `1d2518a4`

**G4 passes for the synthetic local lab.** The [original blocker](workspace51-57.md) is resolved. No open blocker or major finding remains in the reviewed changes against the [brief](../briefs/workspace51-57.md) and [approved plan](../plans/workspace51-57.md).

## Closure regression

In `bee59728`, admission and closure share `tools/_workspace_runtime.py`’s submission builder. Under the tenant and run locks, `tools/_workspace_operations.py` checks the pending request and rebuilds the expected input with the saved thread history. It compares the full payload before writing a receipt or retiring the reservation.

I reran the original missing-history collision through `test_malformed_durable_collision_cannot_retire_reservation`. The router exhausted its attempts on the malformed submission. Closure with the correct operator and revision raised `Conflict`. The pending request survived unchanged and the incident remained inspectable without a receipt. The fix adds no model retry or Core resolution.

## Routing scope

`1d2518a4` changes only tests. The platform markers cover cases that require opening a POSIX store. Invalid-input checks and refusal without writes run independently of those markers. On macOS the test simulated a non-POSIX store and verified the directory stayed empty. Native Windows CLI behavior remains unverified.

## Evidence

`git diff --check 46beaeca..1d2518a4` produced no output. I ran `python -m pytest -q -p no:cacheprovider tests/test_workspace_{operations,routes}.py`. Pytest warned about the unset asyncio fixture loop scope. Output excerpts follow.

```text
collected 21 items

tests/test_workspace_operations.py ....                                  [ 19%]
tests/test_workspace_routes.py .................                         [100%]
============================= 21 passed in 16.34s ==============================
```
