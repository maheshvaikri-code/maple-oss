# Enterprise merge council • Independent QA • 27 December 2026

**PASS for repository integration** of `655a67f..50ec8d7471037e7fd875069ec32d60fdb0647c2b` into main. No new QA blocker found. Security and the other council decisions are independent. This result does not qualify a tag, deployment or production capacity.

## Branch coverage and regression identity

I checked the locally available branch and remote-tracking refs. The count of tips outside the candidate was zero. This checks ancestry without contacting any remote. The range also passed `git diff --check`.

~~~text
$ git for-each-ref --no-merged=50ec8d7 --format='%(refname)' refs/heads refs/remotes | wc -l
       0
$ git rev-list --count 655a67f..50ec8d7
255
$ git diff --stat 869b69a..50ec8d7 | tail -1
 8 files changed, 370 insertions(+)
~~~

The eight additions are QA, review, handoff and retrospective documents. I compared the bytes of every path listed by `git ls-tree -r --name-only 869b69a` in the retained regression source directory and the clean candidate checkout. I then matched changed Python test modules against the JUnit class names. Output below lists files, mismatch count and mismatch paths, then modules, test records, skips and missing modules.

~~~text
2570 0 []
84 1226 0 []
~~~

I reviewed the existing [full regression](studio-lifecycle.md) from `/tmp/maple22qa/release/full` without rerunning it. The command used `python -m pytest -q -o addopts= -rs` with JUnit output. The XML reports zero errors and failures. The retained log ends with

~~~text
6148 passed, 7 skipped, 5 subtests passed in 331.98s (0:05:31)
~~~

The seven skips cover two unavailable-driver cases with NATS installed, two unsupported transport security cases and three absent-protobuf cases. None were in the changed test modules. SHA-256 of reg.xml was `af81bedc658963df4382f1fc345d41ee9b88e36543d795f95b1e373f74a1ae3e`.

## Fresh checks on 50ec8d7

I ran these checks with Python 3.12.16. Pytest-asyncio warned about an unset default fixture loop scope.

~~~text
$ ../maple-oss/.venv/bin/python -B -m pytest -p no:cacheprovider -q -o addopts= -rs tests/test_studio_residents.py tests/error/test_retry_resilience.py tests/test_request_contracts.py tests/test_sqlite_integrity.py tests/security/test_access_token.py tests/test_gate_workflows.py
129 passed in 2.17s
~~~

| Risk | Verified behavior | Result |
|---|---|---|
| Pool disruption | Reuse, cleanup, bounded replacement, changed roster refusal, per-host concurrency | Pass |
| Retry storms | Extreme backoff, invalid budgets, refusal to replay | Pass |
| Invalid requests and credentials | Reject malformed framing before dispatch, missing claims, revocation and expiry during authorization | Pass |
| Corrupt persistence | Invalid stores remain unchanged and corrupt companions fail validation | Pass |
| Merge gate regression | Workflow evidence required on main | Pass |

For the [lifecycle brief](../briefs/studio-lifecycle.md) and [plan](../plans/studio-lifecycle.md), the PostgreSQL and browser checks in the [verification record](studio-lifecycle.md) cover takeover, credential rotation and dual approval. The [site record](studio-lifecycle-site.md) documents the earlier physical rehearsal and short local capacity samples. The physical run predates the retry correction. I did not repeat it or the browser checks. Final cross-host performance and sustained load remain unqualified.

## Follow-up • 50ec8d7 through 0fae8e0

**PASS for merge of 0fae8e0b61acea0c80f620e3aff7e062d63d04f8** within the approved platform scope. POSIX retains the queue, ledger, control, worker and resident success paths. Unsupported platforms must refuse private storage and resident startup. The two production guards run before private file inspection and resident provisioning. The whitespace-insensitive diff preserves the POSIX assertions. The range passed `git diff --check`.

I ran the following on macOS with Python 3.12.16. The two deselections are PostgreSQL lifecycle service cases. The credential tests ran. The same pytest-asyncio configuration warning appeared.

~~~text
$ ../maple-oss/.venv/bin/python -B -m pytest -p no:cacheprovider -q -o addopts= -rs tests/test_studio_{control,dispatch,orchestration,residents,workers}.py tests/durable/test_lifecycle_runtime.py -k 'not test_lifecycle_runtime or credential'
54 passed, 2 deselected in 2.75s
~~~

I also simulated nt in each storage module and checked both absent and pre-existing paths. Refusal left directory contents and sentinel bytes unchanged. A PureWindowsPath worker roster failed before private inspection. The focused suite simulates credential and resident refusal, including checks for attempted launches.

~~~text
tools._studio_leases False Expected a private local POSIX path
tools._studio_leases True Expected a private local POSIX path
tools._studio_dispatch False Expected private POSIX queue and scope fingerprint
tools._studio_dispatch True Expected private POSIX queue and scope fingerprint
tools._studio_directory False Private directory requires POSIX permissions
tools._studio_directory True Private directory requires POSIX permissions
Windows path refused before inspection
~~~

The earlier full regression applies to the baseline. Native Windows CI and the full revised suite were outside this focused local pass.

## PR 33 follow-up • c718c50 through 97c3ed8

**PASS for the focused QA review of 97c3ed885897f11e12b1796f3fa6ac65fd53940f.** Native matrix results for this revision remain pending in this review. I matched the earlier job failures to the changes and ran focused checks under macOS and Python 3.12. The range passed `git diff --check`.

| Earlier job | Observed failure | Check on the revision |
|---|---|---|
| 161319787069 Windows | Partial body retained a worker, unsafe authority rejected failover, three approval setup errors | Both socket shutdown variants passed. POSIX receipt mismatch and approval tests passed. Reviewed Windows refusal assertions for no writes, fencing or promotion. |
| 161319787079 Linux 3.10 | Four SCIM failures on user, paging and discovery responses | Ran the SCIM module with the new absent-query regression. Nonempty queries retain strict parsing. |
| 161319787066 Linux 3.12 | Reporting process could not find initdb | Ran workflow checks and the reporting process with PostgreSQL 17 and pg8000 available locally. |

~~~text
$ ../maple-oss/.venv/bin/python -B -m pytest -p no:cacheprovider -q -o addopts= -rs tests/autonomy/test_listener_resilience.py tests/durable/test_assurance_failover.py tests/test_{gate_workflows,studio_approvals,studio_scim}.py
32 passed in 1.71s
$ initdb --version
initdb (PostgreSQL) 17.12
$ ../maple-oss/.venv/bin/python -B -m pytest -p no:cacheprovider -q -o addopts= -rs tests/test_studio_fleet.py::test_reporting_processes
1 passed in 6.02s
~~~

Both invocations warned about the unset asyncio fixture loop scope. For reporting I supplied the local PostgreSQL binaries on PATH and the durable environment's site-packages on PYTHONPATH. Hosted installation, native Windows and Linux execution, and a full suite rerun were outside this pass.
