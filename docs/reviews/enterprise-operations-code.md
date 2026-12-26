# Enterprise operations code review

Code Reviewer · 2026-12-26 · G4 · `5bea4cd..f8d03f5`

Reviewed the [brief](../briefs/enterprise-operations.md), [plan](../plans/enterprise-operations.md) and [ADR 218](../adr/218-enterprise-operations.md). The opt-in HTTP adapters retain authentication before quota charging. The request wrapper releases capacity in a finally block. I checked error classification, event validation, bounded dimensions, shutdown, report thresholds, incident lookup and ledger projection. No new dependency or root export appeared in the diff. Release documentation and full-suite qualification remain separate gates.

## Findings

1. **[BLOCKER]** `maple/operations/shared.py:49–59` checked the document shape but allowed impossible usage records outside the requested label and zero on the requested label. Validate every scope, label and balance before rollover. Fixed in `aff00f0` and verified below.
2. **[BLOCKER]** `maple/operations/quota.py:179–210` checked the batch insert count but ignored state write counts. Suppressing a state update at rollover made successive calls clear the same window twice. Require one row per state update, check rollover deletion against stored cardinality and roll back on mismatch. Fixed in `8701628` and verified below.

## Evidence

`python -B -m pytest -p no:cacheprovider -q tests/operations` at the initial review, final output line

```text
============================== 49 passed in 4.23s ==============================
```

I supplied malformed usage to the shared store transaction callback with an actor limit of one, seen time 120 and clock 121, then charged actor a. Zero indicates admission. This isolates validation and does not exercise PostgreSQL itself.

```text
{'bad': -2} 0
{'actor/a': 0} 0
{'actor/other': True} 0
```

The same callback probe after `aff00f0`

```text
{'bad': -2} QuotaError
{'actor/a': 0} QuotaError
{'actor/other': True} QuotaError
```

For SQLite I exercised `Quota._charge` twice in separate in-memory transactions with an actor limit of one, a 60-second window, clock 121 and a `BEFORE UPDATE ON state` trigger using `RAISE(IGNORE)`. The result and stored (last_seen, entries) were

```text
0 (60, 0)
0 (60, 0)
```

Repeating the SQLite probe after `8701628` with the initial row committed before fault injection

```text
QuotaError incomplete clock update (60, 0)
QuotaError incomplete clock update (60, 0)
```

The new regression tests cover silent metadata and expiry write failures. I ran `python -B -m pytest -o addopts='' -p no:cacheprovider -q tests/operations` after both fixes. Pytest also warned that the default asyncio fixture loop scope is unset.

```text
....................................................                     [100%]
52 passed in 1.12s
```

## Verdict

G4 passes through `8701628`. Both blockers resolved. G5 owns the live local database and legacy suite evidence.

## Privacy follow-up at `965a1e8`

G4 passes. Trace inheritance now requires the same boundary instance. A nested call across boundaries starts a separate trace and restores the outer context on return. Recorder binding uses its history lock and rejects a different tenant or existing anonymous history. The host still owns direct writes to a recorder and must keep exported files separate.

`python -B -m pytest -o addopts='' -p no:cacheprovider -q tests/operations` emitted the same asyncio configuration warning and finished with

```text
.....................................................                    [100%]
53 passed in 1.04s
```

An independent two-thread probe synchronized two different tenants at a barrier before binding a single fresh recorder. Sorted outcomes

```text
['bound', 'rejected']
```
