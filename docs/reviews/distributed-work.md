# G4 distributed work review

Code Reviewer · 2026-12-24 · `eff0eb6..a19396c`
[Brief](../briefs/distributed-work.md) · [Plan](../plans/distributed-work.md)

**Pass for the private preview** under the documented requirement that every
worker uses the same compiled graph and version as the owner. No open blocker
or major finding.

## Findings

| Severity | Location | Observation | Follow-up |
| --- | --- | --- | --- |
| Minor | `maple/durable/_graph.py:25` | A misconfigured worker can reverse join order. The adapter checks previous names as a set and uses local declaration order. | Before broader deployment, compare the worker's ordered stage definition to the installed definition at registration or verify a shared deployment manifest. |

In a separate local probe I defined and submitted a graph with branches
`("a", "b")`, then intentionally ran a worker compiled with `("b", "a")`
under the same name and version. Its join returned `list(prior.keys())`.

```text
{'join': ['b', 'a']}
```

The owner definition and submission paths reject incompatible plans.
This probe deliberately bypasses the [deployment requirement](../durable-graph.md)
on the worker side. The result limits the guarantee to matching deployments.

## Scope and evidence

I checked graph validation and stage limits, replacement after lease expiry,
stale completion rejection, manifest pinning on partial evaluation submission,
ordered ledger recovery, and scoped mailbox admission. The quota check includes
the tentative insertion after serializing limited admissions. Replays resolve
before the quota check. The inventory includes configured limits and omits
unlimited rows.

The repository environment lacked the PostgreSQL driver and database opt-in.
The initial focused run ended with `25 passed, 12 skipped in 2.64s`. I ran the
same modules with the local durable Python environment and a fresh isolated
PostgreSQL cluster on a private Unix socket with TCP disabled.

```console
$ python -m pytest -o addopts= -q tests/durable/test_{graph,distributed_evaluation,exchange_quota}.py
.....................................                                    [100%]
37 passed in 0.53s
```

This review covers phases 8, 10 and 11. Production election, hosted CI and
endurance qualification remain separate gates.

## G4 recheck at `e40f6ea`

**Pass. The minor finding above is resolved.** The adapter checks the exact
ordered stage arrays against the immutable owner definition before creating
a worker. The SQL function requires a matching workspace and worker capability,
uses a fixed search path and exposes only a boolean. The upgrade instructions
cover reinstalling the function and refreshing existing worker grants.

I repeated the original reversed-order probe with a queued run and verified
that the rejected worker left its history unchanged. The matching worker
then completed that same run. Output from the probe follows.

```text
PLAN_MISMATCH
{'join': ['a', 'b']}
```

I also reran the three focused modules on a fresh local PostgreSQL cluster,
including the unauthorized and stale-worker registration regression.

```console
$ python -m pytest -o addopts= -q tests/durable/test_{graph,distributed_evaluation,exchange_quota}.py
......................................                                   [100%]
38 passed in 0.67s
```
