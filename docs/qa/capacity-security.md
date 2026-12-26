# G5 security review of capacity

**Local engineering sign-off at beed5f0.** Reviewed c45b2a2..8361aa2 against the [brief](../briefs/capacity.md) and [plan](../plans/capacity.md), then checked the queue fix at beed5f0. Public signatures and defaults remain intact. Live PostgreSQL verification belongs to the central lab run. Current advisory evidence remains required before release.

## Finding and resolution

**Medium, resolved.** In 8361aa2 a Python string subclass could override the encoder used for the 256-byte filter check. An unhashable subclass could also interrupt cache invalidation after insertion into the task map. Ordinary decoded JSON strings do not have those behaviors. The fix normalizes both inputs to built-in strings before validation and hashing. The new test_cache_keys_use_builtin_string_semantics covers unhashable names, cache invalidation and the UTF-8 limit.

## Trust boundaries

- Queue misses retain bounded type names only. Capability checks still run for matching work. The host selects the tenant, and the shared limiter checks integer costs under a lock before dispatch. Cleanup releases reservations even on interruption. This quota covers one process.
- Worker reuse is scoped to one database configuration, pool instance and process. Each session has one executor thread. The worker allowlist leaves setup on fresh connections. Calls keep bound arguments and existing server authorization. Session reset follows commit confirmation. Failures dispose of the connection without automatic replay.
- The lab uses synthetic payloads, fixed roles, bound workspace values and controlled child processes. CI uses a quoted temporary report path. No new dependency, secret logging, shell interpolation or TLS relaxation appeared in this change.

## Local evidence

Using /tmp/maple-durable-1223/env/bin/python, ran pytest on the connection capacity, tenant capacity, queue capacity and engineering evidence modules with -o addopts= -q -m 'not durable'. The two live database cases were reserved for the central run. The first output line is from 8361aa2 and the second includes the fix. Pytest also warned about the unset asyncio fixture loop scope.

```text
67 passed, 2 deselected in 3.86s
68 passed, 2 deselected in 3.25s
```

Ran tools/check_secrets.py --base with the full c45b2a2 SHA through beed5f0. Applied its configured has_secret patterns to tracked and nonignored regular files at 8361aa2. Ran pip check and pip-audit --dry-run --local for offline inventory only. No live advisory query was made.

```text
Secret scan clean across 9 commit(s).
working files 2241 matches 0
No broken requirements found.
INFO:pip_audit._audit:Dry run: would have audited 91 packages
```

Bandit on the four runtime files and tools/check_test_evidence.py at 8361aa2 reported the following severity totals.

```text
        Undefined: 0
        Low: 3
        Medium: 1
        High: 0
```

All four sites predate the diff. B405 and B314 cover the local pytest XML parser, which caps reads at 16 MiB and rejects DTDs and NULs before UTF-8 parsing. Keep this restricted to locally generated reports. B101 checks a timeout invariant. B110 isolates callback exceptions and remains a diagnostic limitation. Neither queue site makes an authorization decision.

## Approved public options at 18a1fd6

**Local security sign-off extends through 18a1fd6.** The updated plan authorizes two keyword-only options after the initial review. Omitting either or passing None preserves its previous behavior. Boundary validates a host-supplied TenantCapacity instance and keeps the ceiling read-only through its public property. Hosts must select trusted tenant identities and costs. run_pool validates the connection limit before registration, scopes reuse to that invocation and withdraws workers before disposing sessions. The burst test now uses the public option. No dependency changes or new security findings.

Scanned commits since beed5f0 and ran Bandit on pool.py and runtime.py. Ran pytest with -m 'not durable' on the connection capacity, tenant capacity and burst modules, then explicitly selected test_public_pool_refuses_invalid_limit because its module-wide durable marker also covers three cases requiring no database. Four live cases remain with the central lab.

```text
Secret scan clean across 4 commit(s).
No issues identified.
24 passed, 7 deselected in 0.15s
3 passed in 0.02s
```

## Final factory removal at d9989a6

**Local security sign-off stands.** Reviewed 18a1fd6..d9989a6. The sole runtime change removes the interim private factory. No code or tests still reference it. Boundary rejects a boolean, integer, string or dictionary as a limiter. None still opts out, while TenantCapacity(None) fails validation. The operator guide covers trusted host policy, process boundaries and reconciliation after uncertain writes. Keep admission calls outside assertions when adapting examples for optimized Python.

Ran the incremental secret scan, tenant capacity test module and Bandit on maple/operations/runtime.py.

```text
Secret scan clean across 3 commit(s).
15 passed in 0.06s
No issues identified.
```
