# Web Fleet security review · G5

Reviewed `5824368a..fbd82f8` against ADR 267 and the Web enterprise brief and plan. Scope is the disposable synthetic lab on a trusted workstation. The host owns identity grants, private PostgreSQL socket, workflow registration, release parents and public key pin. An untrusted client must never choose its tenant or role, execute code, carry an approval into a branch or select an unverified release.

## Findings on fbd82f8

**Medium · administrative accountability.** In `fleet_access.py` authentication records permission before a mutation. In `fleet_runs.py` dispatch overwrites the last operator. There is no durable sequence of applied worker revisions. With a disposable database, calling authenticate then dispatch for a pause, a stale retry and a resume produced this output from the operations and audit projection.

```
applied True 0
stale worker state
applied False 1
[('sam', 'dispatch', 'allowed'), ('sam', 'dispatch', 'allowed'), ('sam', 'dispatch', 'allowed'), ('sam', 'login', 'allowed')]
```

Revocation also records operator and target separately. Record the operator, target and committed change in the same transaction. Constrain the browser revocation target to tenant grants so a mistyped identifier or pasted code cannot create a new actor and persist in audit.

## Controls inspected

- One-use codes expire in the issuer. Interactive lab startup prints codes only on a terminal. Session digests, expiry, per-actor quotas and disabled state live in PostgreSQL. The host rechecks each request. Revocation blocks subsequent authorization. Already authorized work can finish.
- Loopback binding, exact Host and POST Origin, bounded JSON, explicit asset and action routes, bearer headers, same-origin fetch with redirects rejected, DOM text rendering, no-store and frame restrictions protect the browser boundary. SDK logout clears the local handle even on transport failure. The extension is unchanged.
- SQL values use parameters. Tenant and actor derive from the session. Workflow requests persist the actor and intent. Decisions require a different actor and an exact locked checkpoint. Only registered offline factories handle allowlisted input. Observe projections omit ticket contents.
- The release CLI verifies fixed inventory, Ed25519 signature and asset digests using a separate trusted pin. It stages verified bytes, serializes writers and verifies the selected build again before serving or rolling back. Directory ownership and integrity of the operator-controlled filesystem remain assumptions. No new shell evaluation or imported executable input was identified.

## Local evidence

`python tools/check_secrets.py --base "$(git rev-parse 5824368a)"` and the same scanner's has_secret function on changed working files returned

```
Secret scan clean across 11 commit(s).
30 paths, 0 matches
```

`python -m pytest -q apps/maple-web/tests/test_fleet_{gateway,access}.py` returned

```
============================== 10 passed in 6.29s ==============================
```

From apps/maple-web, `node --test tests/releases.test.mjs tests/fleet-sdk.test.mjs` returned

```
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2321.020792
```

No dependency or lockfile changes. Local `python -m pip check` and Web `npm audit --offline` returned

```
No broken requirements found.
found 0 vulnerabilities
```

No external advisory lookup was authorized. Offline npm results cannot establish advisory freshness. pip check verifies dependency compatibility only. pip-audit was unavailable. External release clearance remains outside this review.

## Correction and sign-off

**Resolved in the working changes over fbd82f8. G5 security passes for the synthetic local lab only.** Reviewed the changed Access, gateway, Runs and SDK paths. The mutation transaction now records the operator and target, with a separate pause or resume event and resulting revision only when the worker update succeeds. The server rejects revocation targets outside the tenant grant map. Detail reads use one consistent snapshot. The regression checks cover pasted codes, cross-tenant revocation, operator attribution, a stale duplicate pause and a concurrent review.

`python -m pytest -o addopts= -q apps/maple-web/tests/test_fleet*.py` emitted a pytest-asyncio fixture scope deprecation warning and returned

```
..........................                                               [100%]
26 passed in 6.59s
```

A separate in-memory TypeScript transpilation with a synthetic operator response and a deep equality assertion on the returned audit array printed

```
SDK audit fields retained
```

The changed-file credential scan after the correction returned

```
30 paths, 0 matches
```
