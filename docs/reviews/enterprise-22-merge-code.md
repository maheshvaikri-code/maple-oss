# Enterprise merge council · Code review

Code Reviewer · 2026-12-27 · Class L · G4 · enterprise and startup profiles enabled

**Pass for merge to main at 50ec8d7 against 655a67f.** No open blocker or major finding identified. This vote covers source integration only. Deployment, promotion and site qualification remain separate.

## Review scope

I checked the phase review dispositions and matched each of the 22 changed [briefs](../briefs/) by filename to its plan, review, QA and release record. I sampled implementation changes at shared boundaries across the range. The phase reviews supply the detailed per-feature coverage.

- The shared HTTP decoder rejects ambiguous framing, duplicate object keys and non-finite numbers. The queue normalizes strings before caching misses, preserves deferred entries and invalidates type misses on insertion. Breaker completion checks its original generation before changing recovery state. See [contracts](request-contracts.md), [capacity](capacity.md) and [resilience](resilience.md).
- Worker session reuse is opt-in. Checkout reserves a single executor lane and disposal follows a failed transaction or unsuccessful reset. Studio keeps worker I/O outside the authority lock. I checked roster binding, revalidation on provisioning, session retirement, lease expiry, command version and reviewer separation against the [lifecycle plan](../plans/studio-lifecycle.md).
- I checked the corrected three-host rotation and the reservation serial after deferral against the [review](studio-lifecycle.md) and [brief](../briefs/studio-lifecycle.md). An already authorized computation can outlive its lease. Settlement checks ownership again. The synthetic jobs must remain safe to repeat.
- The [full regression record](../qa/studio-lifecycle.md) covers 869b69a and records seven skips. I verified that only documentation changed since then. I did not repeat that full suite, the browser matrix or physical trials.

## Independent execution

Commands ran at 50ec8d7. The branch check uses local and cached remote-tracking refs only. Both pytest runs warned about the unset pytest-asyncio default fixture loop scope. Output excerpts follow.

```console
$ git diff --shortstat 655a67f..50ec8d7
 517 files changed, 45700 insertions(+), 1066 deletions(-)
$ git diff --check 655a67f..50ec8d7 && echo DIFF_CHECK_OK
DIFF_CHECK_OK
$ git diff --exit-code 869b69a..50ec8d7 -- . ':(exclude)docs' && echo NON_DOCS_IDENTICAL
NON_DOCS_IDENTICAL
$ git for-each-ref --no-merged 50ec8d7 --format='%(refname)' refs/heads refs/remotes | wc -l
       0
$ ../maple-oss/.venv/bin/python -m pytest -q -o addopts= tests/test_studio_residents.py tests/test_studio_workers.py
18 passed in 0.89s
$ ../maple-oss/.venv/bin/python -m pytest -q -o addopts= tests/error/test_*resilience.py tests/task_management/test_{queue_capacity,executor_resilience}.py tests/operations/test_tenant_capacity.py tests/state/test_database_integrity.py tests/test_{http_contract,sqlite_integrity,request_contracts}.py tests/security/test_{managed_policy,federated_tokens,policy_watch}.py
231 passed in 1.50s
```

## Follow-up at 0fae8e0 · Windows refusal

**Pass for merge through 0fae8e0.** Reviewed 50ec8d7..0fae8e0 independently. The storage guard precedes filesystem inspection. Resident setup refuses unsupported pipes before roster access or worker startup. Five plans replace a workstation path with a repository variable.

I compared Python syntax trees for all six changed test modules. No previous test function was removed. All prior dispatch test functions and all prior orchestration tests except the CLI test have identical syntax trees. I checked that the CLI, control, credential, worker and resident changes retain prior POSIX assertions. The Windows branches test refusal without claiming native support.

Executed in the merge checkout on macOS. The two isolated database tests require a PostgreSQL fixture. The warning about pytest-asyncio fixture scope persisted.

```console
$ git diff --check 50ec8d7..0fae8e0 && echo DIFF_OK
DIFF_OK
$ ../maple-oss/.venv/bin/python -m pytest -o addopts= -q tests/test_studio_{control,dispatch,orchestration,residents,workers}.py tests/durable/test_lifecycle_runtime.py -rs
54 passed, 2 skipped in 2.79s
```

I also patched each module's OS reference to report nt, checked absent and pre-existing sentinel files for unchanged contents and directory entries, and passed a PureWindowsPath to worker configuration with private file inspection forbidden. These are simulated checks. I did not execute on Windows.

```text
tools._studio_dispatch refused both cases
tools._studio_leases refused both cases
tools._studio_directory refused both cases
Expected absolute private worker directory
```

## PR 33 follow-up at 97c3ed8

**G4 pass for c718c50..97c3ed8.** No open blocker or major finding in this delta. I compared the changes to the original Windows job 161319787069 and Linux jobs 161319787079 and 161319787066.

- The listener now limits each buffered read to the remaining ingress time, restores the socket timeout in a finally block and rechecks admission before dispatch. The original partial-body test remains alongside the case where shutdown only affects the writer.
- The failover and approvals tests exercise platform refusal before writes. The failover adapter still checks the mismatched receipt independently. POSIX retains the original approval and promotion assertions.
- SCIM bypasses strict parsing only when the query is empty. The PostgreSQL provisioning condition matches the reporting test's existing POSIX and Python 3.11+ scope. The matrix and pytest command remain intact.

Local macOS execution on Python 3.12 included a disposable PostgreSQL reporting run. Both pytest invocations warned about the unset asyncio fixture loop scope. I also ran the failover test and approvals fixture with module-local platform flags set to simulate Windows. Native Windows and Linux results for the revised commit remain with CI.

```console
$ git diff --check c718c50..97c3ed8 && echo DIFF_OK
DIFF_OK
$ ../maple-oss/.venv/bin/python -m pytest -o addopts= -q tests/autonomy/test_listener_resilience.py tests/durable/test_assurance_failover.py tests/test_{gate_workflows,studio_approvals,studio_scim}.py -rs
32 passed in 1.81s
$ PATH=/tmp/maple-durable-1223/pg/bin:$PATH /tmp/maple-durable-1223/env/bin/python -m pytest -q -o addopts= tests/test_studio_fleet.py::test_reporting_processes -rs
1 passed in 5.21s
```

Simulation output

```text
Non-POSIX failover and approval refusal passed
```
