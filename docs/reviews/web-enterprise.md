# Web Fleet G4 review · 5824368a..fbd82f84

Code Reviewer · 2026-12-30 · [brief](../briefs/web-enterprise.md) · [plan](../plans/web-enterprise.md) · [ADR 267](../adr/267-web-enterprise.md)

## Findings

| Severity | Location under apps/maple-web | Evidence and correction | Resolution |
|---|---|---|---|
| BLOCKER | fleet_runs.py 178–186 | Under READ COMMITTED, a decision committed between the job and review queries produced an impossible detail record. Use a single statement or a repeatable read snapshot. Add a test interleaving the commit. The write-side digest and state checks still reject a second answer. | Fixed at 6fe55a54 |
| MAJOR | src/fleet.ts branch and fleet_gateway.py 130–137 | Partial&lt;Context&gt; promises a one-field edit that the gateway rejects. Type the argument as either the full replacement or an empty rerun object. Add a compile-time consumer check. | Fixed at 6fe55a54 |
| MINOR | tests/test_fleet_gateway.py 114–124 | The test waits for red registration but immediately indexes blue. The worker registers red first. Wait for both in the bounded readiness loop. | Fixed at 6fe55a54 |

## Execution

Used the lab environment and private socket database. The Python suite emitted a pytest-asyncio deprecation warning about default fixture loop scope.

```text
$ python -m pytest -o addopts= -q apps/maple-web/tests/test_fleet*.py
.........................                                                [100%]
25 passed in 7.54s
$ cd apps/maple-web && node --test tests/fleet-sdk.test.mjs tests/releases.test.mjs
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2146.107083
```

For a support run paused for review, wrapped _job to commit an independent approval through a second connection immediately after reading the job. Printed the detail status, presence of a decision and refreshed status.

```text
interrupted True queued
```

Separately simulated SystemExit after a denied WorkflowTimeline.resume had committed, before the queue update. A replacement worker recovered the original worker attribution, answer and outcome.

```text
worker
False
stopped
```

## Scope and verdict

Reviewed queue claims, request deduplication, branch eligibility, budget and registration checks, checkpoint recovery, access boundaries, private SDK, local release handling and CI wiring. Registrations stay host-owned and offline. Tests exercise conflicting requests, competing workers, stale or self-approved decisions, branch isolation, unfinished reservations and revision changes. Restart coverage assumes the disposable PostgreSQL cluster survives. Browser appearance and cross-engine evidence belong to the separate G5 run. The reviewed range contains no release changelog entry.

**Return to G3** for the open findings.

## G4 recheck · 6fe55a54

**Pass.** All three findings closed. The original interleaving probe now reads a consistent pre-decision snapshot, then observes the committed state on refresh. The regression suite also covers the interleaving and waits for both worker registrations. The strict consumer check against generated declarations accepts a full edit and an empty rerun, and requires the partial edit to fail type checking. It exited 0 without diagnostics.

```text
interrupted False queued
$ python -m pytest -o addopts= -q apps/maple-web/tests/test_fleet*.py
..........................                                               [100%]
26 passed in 6.93s
$ cd apps/maple-web
$ ./node_modules/.bin/tsc --noEmit --strict --target es2022 --moduleResolution bundler tests/fleet-consumer.ts
$ node --test tests/fleet-sdk.test.mjs
ℹ tests 2
ℹ suites 0
ℹ pass 2
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 37.574416
```
