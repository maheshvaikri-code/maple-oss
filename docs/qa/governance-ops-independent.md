# Independent QA • Phase 11 governance operations

26 December 2026 · QA Engineer · enterprise and startup profiles enabled

Reviewed 945838c..e010fdef8d36ec01d83236e1384b36ffcb39a554 against the
[brief](../briefs/governance-ops.md) and [plan](../plans/governance-ops.md).

**QA Engineer sign-off — Phase 11 acceptance criteria passed at e010fde.**
Two first-attempt runs on the disposable PostgreSQL
lab under Python 3.12 completed with exit code 0. No skips or failures.
Both emitted the pytest-asyncio deprecation warning about the unset
`asyncio_default_fixture_loop_scope`. Full regression and security sign-off
are separate central checks.

| Brief | Evidence and observed behavior |
|---|---|
| 1 | Policy changes and console tests exercised separate author and reviewer sessions, durable reads from new clients, rejection, bad confirmation, role switching, expiry, replay and concurrent approval. Exactly one concurrent publish succeeded. The other returned POLICY_CONFLICT. My tests used multiple console invocations in one Python process. The integrator separately verified persistence across processes and writer loss. |
| 2 | The console onboarded two grants, retained access after a rejected removal and denied the same running node after approved removal. Supplemental tests checked concurrent expiry and revocation across running nodes. |
| 3 | Watch and console tests checked content drift at equal versions, version drift, first-drift exit 3, expiry at the time boundary, redaction, wrong tenant and unavailable authority. The live console counted two allows and one denial. Malformed JSON, duplicate keys, invalid UTF-8 and one byte above 1 MiB were rejected. Exactly 1 MiB loaded. |
| 4 | Recovery test exercised disposable writer loss and promotion. It verified version 2, one retained grant, denial on writer loss, stale acknowledgement refusal and counts of one allow and one denial rising to two each after resumption. |
| 5 | Reviewed [operator trial evidence](governance-ops-site.md). Both hosts recorded 24 allows and 24 denials. Client p95 measured 18,356 and 24,879 µs against server p95 of 5,251 and 6,700 µs respectively. This was a remote client trial with local policy execution. No remote rerun by QA. |

## Evidence reviewed for proposal continuity

I reviewed the integrator’s [operator continuity probe](governance-ops.md#recovery-and-operator-continuity).
It ran separate console processes and recovered a pending proposal with the
same confirmation after standby promotion. Self-review and replay were refused,
the reviewer published version 2 and subsequent offboarding published version 3.
That probe supplements my local tests. I did not repeat it.

## Commands and output

With the supplied lab environment sourced and MAPLE_TEST_HARNESS_DRILL=1,
the targeted runs also covered rejection of invalid engineering test reports.

~~~sh
pytest -o addopts= -q tests/durable/test_governance_console.py tests/durable/test_governance_recovery.py tests/durable/test_policy_changes.py tests/security/test_policy_watch.py tests/test_engineering_evidence.py
~~~

~~~text
........................................................................ [ 98%]
.                                                                        [100%]
73 passed in 9.53s
~~~

~~~sh
pytest -o addopts= -q tests/durable/test_authority.py::test_expiry_during_row_lock_is_checked_at_dispatch tests/durable/test_policy_nodes.py::test_revocation_across_running_nodes tests/security/test_distributed_policy.py::test_expiry_during_acknowledgement
~~~

~~~text
....                                                                     [100%]
4 passed in 1.52s
~~~
