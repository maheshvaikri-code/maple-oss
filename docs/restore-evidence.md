# Compare a restored MAPLE workspace

Use this read-only tool with the [state continuity runtime](state-continuity.md)
before releasing a restored workspace to workers. It compares two points in
time. It cannot stop writers, promote a standby or authorize dispatch.

## Run the included stale-backup drill

Use a non-root lab account on a machine with PostgreSQL 17 tools including
initdb and pg_ctl on PATH. In the extracted kit and a new Python 3.12 virtual
environment, run the following commands. The test provisions private local
storage for synthetic data and needs no network service.

```sh
shasum -a 256 -c SHA256SUMS
python -m pip install ./*.whl pg8000 pytest pytest-asyncio
mkdir verification
tar -xzf source.tar.gz -C verification tests tools pyproject.toml
cd verification
MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -o addopts= -q -rs tests/durable/test_restore_evidence.py
```

Require a pass with no skips. The exercise checks a matching reference and
a later reference that detects lost changes in a stopped copy. Keep the
test cluster separate from real workspaces.

## Before a planned recovery

1. Identify the source cluster, database, workspace and cutover. Fence
   all writers and administrative changes. Drain in-flight operations and
   capture outstanding provider acknowledgements and client receipts.
2. Use an independently administered operations login. It needs a MAPLE
   operator grant in the workspace, schema usage, execution of
   `maple_v1.allowed(text,text,text)`, access to pg_catalog.pg_roles and
   complete SELECT visibility on all tables listed below. These privileges
   can expose data in **other workspaces**. Never grant them to application
   users. Use verified TLS or a protected private socket. An incomplete
   installation or filtered table visibility must stop comparison.
3. Capture a reference on the trusted source before taking it offline.
   Retain it outside the backup's failure domain. Record its exact SHA-256,
   workspace, source identity, policy revision, operator, timestamp and
   cutover position in a separately controlled record. Protect both copies.
   The digest alone cannot establish authorship, freshness or completeness.
4. Restore with writers and workers still fenced. Verify the cluster,
   timeline and target identity separately. Use the independently retained
   digest for this cutover. Never calculate the expected digest from an
   untrusted file at recovery time.
5. Treat any mismatch, error, timeout or missing reference as a stop.
   A match is only one check. Reconcile independent receipts, external
   effects, current identity policy, grants, writer fencing and the
   [standby checks](durable-readiness.md) before an operator decides
   whether to resume. Check every expected workspace separately.

## Capture and compare

Set the existing MAPLE database environment for the source. These examples
use a workspace named review and a fresh private file. Do not redirect
stderr to the reference. Store only a successful capture.

```sh
set -eu
umask 077
set -C
python -m maple.durable.evidence capture -- review > review.json
shasum -a 256 review.json
```

In a separate shell configured for the restored database, obtain
`EXPECTED_SHA256` from the protected cutover record. Keep the exact
reference bytes, including the final newline.

```sh
python -m maple.durable.evidence compare --sha256 "$EXPECTED_SHA256" -- review review.json
```

Keep the `--` separator before positional values, especially names beginning
with a hyphen. Standalone help exits successfully without a check. For
automated comparisons require both exit 0 and the parsed JSON result
`{"matched": true, "changed": []}`.

| Exit | Meaning | Operator response |
| --- | --- | --- |
| 0 | Capture completed or all categories match | Continue independent verification |
| 1 | One or more categories differ | Keep dispatch paused and investigate the reported categories |
| 2 | Invalid evidence, configuration or database error | Verify access, pin, target and reference integrity |

Use the Python API when the host supplies protected storage. Compare
returns a sorted tuple of changed category names, empty on a match.
Handle DurableError as a failed check. Treat unexpected exceptions as a
stop as well. Do not print or attach raw reference data to an incident.

```python
from maple.durable.evidence import capture, compare

# Source operation while writes are fenced.
reference = capture(source_db, "review")
# After restoring, load the reference and pin from separate trusted stores.
changed = compare(restored_db, "review", reference, expected_sha256=trusted_pin)
if changed:
    raise RuntimeError(f"Recovery blocked by changes in {changed}")
```

## Production release checks

Use the same evidence commands for [registered production workflows](production-runtime.md). On a database with the optional gate installed, the dedicated evidence reader needs SELECT on production_workspaces to check enrollment. Enrolled workspaces also require SELECT on production_releases and production_history. Verify these permissions after installation. Never add them to Studio, submitter or worker logins.

- A **definitions** difference can indicate changed enrollment, live or proposed versions, a different proposer, revision, or a changed admission trigger or routine.
- An **events** difference can indicate changed approval history even when the same version is active. Check the independently recorded decisions before restoring access.
- A partial installation of the three production tables blocks capture across the database with INVALID_ADMISSION. A missing, disabled or filtered admission trigger blocks capture for enrolled workspaces. Keep dispatch stopped. Restore the reviewed installation and repeat the comparison against the original trusted reference.

On upgrade, reinstall the reviewed gate as owner and reapply the [dedicated Studio grants](production-admin.md). Capture now includes both the role check and release summary definitions on upgraded databases. Having just one of these helpers blocks capture for enrolled workspaces. Legacy gates without either helper retain their previous inventory. Refresh the independently trusted reference after the upgrade.

The category names and JSON format are unchanged. A production reference from before this check omits release evidence. Capture and independently pin a new reference on the **trusted, fenced source** before cutover. If the source is lost, use independent release records and escalate for manual reconciliation. Keep the tool version and PostgreSQL major version identical across the comparison. Use the same evidence-aware reader for rollback. An older reader cannot prove release continuity.

For a local exercise of duplicate submissions, pause, cold restore, comparison and drain on a temporary PostgreSQL database, run

~~~sh
MAPLE_GRAPH_RESTORE=1 python -m pytest -o addopts= -qs tests/test_production_recovery.py tests/test_production_evidence.py
~~~

## Coverage and exclusions

| Category | Source in maple_v1 |
| --- | --- |
| grants | grants and login capability for each named principal |
| definitions | definitions and guard_plans, including active policy pins. Enrolled workspaces also include production_workspaces, production_releases and the release gate definitions |
| capacity | capacity and configured pending mail limits from mail_limits |
| runs | runs and guard_runs, including approval bindings, effect intents and checkpoints |
| tasks | tasks belonging to workspace runs |
| events | workflow events, guard_events and enrolled production_history for the workspace |
| mail | mail_requests, including stored replies |
| coordination | coordination_versions, including past owners, turns and facts |
| succession | succession_rules, including disabled rules |

Guarded graph records are included in the existing categories. Rehearse the
upgrade on an isolated copy. A reference captured before guarded records
were included cannot establish guarded history continuity. Capture fresh
evidence on the trusted, fenced source with the upgraded tool. If the source
is unavailable, require independent reconciliation before dispatch.

To reproduce recovery of a pending graph review on a temporary cold copy
with local PostgreSQL tools and the test dependencies installed, run

```sh
MAPLE_GRAPH_RESTORE=1 python -m pytest -o addopts= -q tests/durable/test_graph_restore.py
```

The manifest contains a version, workspace, counts and content digests.
It can still expose activity levels and allow guesses about low-entropy
data. Protect it like other recovery evidence. The data owner defines
retention and legal holds. Use the same tool version, installed schemas
and PostgreSQL major version at both ends. The read transaction can sort
large tables and hold a long-lived snapshot. Size the recovery window
with representative history and temporary storage.

This comparison excludes transient discovery, active sessions, broker
permissions, credentials, role memberships, database ACLs, executable
definitions of SQL functions other than production_admit, production_control,
production_status, production_summary and production_login for enrolled
workspaces, external systems and other workspaces.
A separately retained database-derived manifest cannot detect a record
that was already missing when the reference was captured. Keep independent
receipts and identity records. For an unplanned outage without a current
reference, escalate for manual reconciliation. Do not generate a new
reference from the restored database to clear a mismatch.
