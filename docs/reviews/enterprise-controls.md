# G4 code review · enterprise controls

**Verdict — pass at ded1614.** Both major findings are resolved.
Reviewed the [brief](../briefs/enterprise-controls.md) and
[plan](../plans/enterprise-controls.md) against `5688bb1..ded1614`, including
the stream implementation, live probes, workflow guards and rollback checks.

1. **[MAJOR] Fixed in 9bb191a** · `maple/durable/_failover.py:97`. Previously a malformed or
   duplicate receipt ID consumed the single attempt and stopped a healthy
   writer before validation. Check tuple type, count, ID format and
   uniqueness before creating the marker. Test that neither the marker
   nor the stop occurs. Using the test pair with the real readiness check
   for `(_ID, _ID)` and `("bad",)` produced

   ```text
   DurableError INVALID_LEDGER stops 1 promotions 0
   DurableError INVALID_LEDGER stops 1 promotions 0
   ```

2. **[MAJOR] Fixed in 9bb191a** · `maple/durable/_failover.py:84`,
   `tests/durable/test_failover.py:53`. The main CI matrix runs the full
   suite on Windows. Controller success tests require POSIX owner checks
   and directory fsync. Explicitly refuse unsupported platforms, test
   that refusal everywhere and limit POSIX-specific scenarios to POSIX.
   A local simulation replacing the module's OS binding with
   `SimpleNamespace(name="nt")` produced

   ```text
   AttributeError 'types.SimpleNamespace' object has no attribute 'geteuid' stops 0 promotions 0
   ```

3. **[BLOCKER] Resolved before commit** · `.github/workflows/durable.yml`.
   Combining the hashed NATS requirement and unhashed lock caused
   `ERROR:pip_audit._cli:requirement annotated-types==0.8.0 does not contain a hash`.
   The committed step freezes the installed test environment and runs
   pip-audit separately. The hashed NATS installation remains intact.

## Recheck

The controller now validates the ledger before claiming the attempt.
The Windows simulation also sets the new import-time POSIX flag to false.
The same probes, in order, produced

```text
DurableError INVALID_LEDGER stops 0 promotions 0 marker False
DurableError INVALID_LEDGER stops 0 promotions 0 marker False
DurableError UNSAFE_AUTHORITY stops 0 promotions 0 marker False
```

I checked the bounded wait for TLS rejection logs and ran the focused
suite with the PostgreSQL standby drill enabled. An earlier run omitted
the drill flag and reported `103 passed, 1 skipped in 1.04s`.

```text
$ MAPLE_TEST_HARNESS_DRILL=1 python -m pytest tests/durable/test_{conditional,custody,failover,readiness,rollback}.py tests/broker/test_fleet_rotation.py tests/monitoring/test_resume.py tests/test_durable_workflow.py -o addopts= -q
104 passed in 2.33s
$ python -m tools.durable_failover_drill
private failover lab retained at /tmp/maple-failover-vs0itcds
refused STALE_REQUEST
writer excluded, receipt and fork verified in 0.285s
refused AUTHORIZATION_CONSUMED
synchronous replacement verified, 1/1 results, all servers stopped
```

I checked dependency collection only. The local environment includes an
editable checkout absent from CI, so I excluded that checkout. The local
package count differs from the hosted environment. The dry run gave no
vulnerability evidence.

```text
$ python -m pip freeze --all --exclude-editable > "$d/qualification.txt"
$ pip-audit --dry-run --strict --no-deps --disable-pip -r "$d/qualification.txt"
INFO:pip_audit._audit:Dry run: would have audited 90 packages
```

## Local evidence

With disposable PostgreSQL and loopback NATS, before corrections

```text
$ python -m pytest tests/durable/test_{conditional,custody,failover,rollback}.py tests/broker/test_fleet_rotation.py tests/monitoring/test_resume.py tests/test_durable_workflow.py -o addopts= -q
87 passed in 1.08s
$ python -m tools.durable_failover_drill
private failover lab retained at /tmp/maple-failover-0qkpp5to
refused STALE_REQUEST
writer excluded, receipt and fork verified in 0.278s
refused AUTHORIZATION_CONSUMED
synchronous replacement verified, 1/1 results, all servers stopped
```

The Python grammar check used Python 3.12 with the Python 3.8 grammar.
No native Windows or hosted CI run was performed during this review.
