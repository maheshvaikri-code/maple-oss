# MAPLE enterprise recovery checks

An old backup can agree with its original manifest after a client has
received a newer acknowledgement. Keep dispatch stopped until operators
can account for both observations. This kit adds independent checks to
the [workspace comparison](restore-evidence.md).

## Exercise the kit

Use an unprivileged local account and a fresh Python 3.12 virtual environment.
Put PostgreSQL 17 initdb, pg_ctl and postgres on PATH. Start in the extracted
kit. Confirm the archive digest against the release record before opening it.

```sh
shasum -a 256 -c SHA256SUMS
python -m pip install ./*.whl pg8000 pytest pytest-asyncio
mkdir verification
tar -xzf source.tar.gz -C verification tests tools pyproject.toml
cd verification
MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -q -o addopts= -rs tests/durable/test_audit.py tests/durable/test_identity_drill.py tests/durable/test_restore_evidence.py tests/durable/test_enterprise_recovery.py
```

Require passes with no skips. The drills use synthetic records in private
temporary clusters. Keep production credentials out of this environment.
See [receipt checks](reconcile.md) for workspace reconciliation, using
a separate disposable database. The combined drill demonstrates a backup
that matches its old snapshot while missing a grant and an accepted run.

## Decide whether recovery can proceed

Choose a unique cutover ID shared by the receipt and audit records.
Use 1–100 ASCII letters, digits, underscores or hyphens so that both
formats accept the same value. Bind each pin to this ID in the trusted
register. Never combine batches from different cutovers.

| Owner | Evidence to collect while writes are stopped | Stop condition |
| --- | --- | --- |
| Incident lead | Cluster identity, database, timeline, cutover ID, final durable write position, complete workspace and client list | Unknown writer or missing evidence |
| Infrastructure | Independent fence for the former writer, stopped dispatchers, drained clients, standby replay through the required position | Lost connectivity without positive proof of fencing |
| Identity | Current grants, login status, policy revision, terminated sessions and replacement credentials | Recycled identity, old access or unexplained difference |
| Client owners | Acknowledged run and request IDs with original submission keys and observed reply status | Missing acknowledgement, conflicting identity or reply |
| Audit owner | Trusted event range and independently retained commitment for each batch | Missing or inconsistent events, rollback, or unknown interval |
| Data owner | Applicable retention window, current holds, archive verification and independent backup inventory | Unknown hold status, failed readback or expired evidence needed for recovery |

1. Use the [standby checks](durable-readiness.md) before any promotion.
   Record the time, operator and independent source for each decision.
   The [identity drill](identity-drill.md) covers the local failure path.
   Production fencing must prevent a former primary from restarting or
   receiving writes through another client path.
   For broker credentials, follow the [rotation procedure](qa/enterprise-rotation.md).
   An existing connection received traffic after the lab broker changed issuers.
2. Compare all nine [workspace categories](restore-evidence.md). Run
   [receipt and grant reconciliation](reconcile.md) separately using the
   client and identity records for this exact cutover. Check every workspace.
   Never rebuild independent inputs from the candidate. Reconcile any extra
   work and all customer-visible effects with external providers.
3. Verify [audit batches and retained copies](audit.md). Compare the
   expected stream list and final position with the observer outside MAPLE.
   A missing final batch can escape comparison if the checkpoint is old.
4. Treat errors, unexplained differences, absent checks and timeouts as
   blockers. Preserve evidence and escalate to its owner. After any change
   repeat the checks under the same fence. Only the incident lead may
   authorize a restart under the site's recovery procedure.

## Evidence handling

Client IDs, principals, submission keys, event metadata and activity counts
can be sensitive. Use opaque keys. Keep payloads, credentials and personal
details out of labels and diagnostics. Separate read access for recovery
operators from control of pins and archive custody. Use the site's protected
storage and authenticated transport. Record approved purpose, access,
retention and holds for each copy before ingesting real data.

The site supplies independent storage, observer coverage, operator identity
and current policy. These modules do not provision a collector, disconnect
production clients, schedule purges or grant a compliance status. To retire
the preview stop invoking the checks, preserve the matching build and
protected evidence, and continue manual reconciliation under the fence.
