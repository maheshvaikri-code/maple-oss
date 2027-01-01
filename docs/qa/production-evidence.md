# Production evidence qualification · January 1, 2027

[Plan](../plans/production-evidence.md) · [Independent verification](production-evidence-independent.md) · [Security](production-evidence-security.md) · [Review](../reviews/production-evidence.md)

Before the fix, proposal and enrollment did not change the trusted reference.

~~~text
FAILED tests/test_production_evidence.py::test_release_and_audit_are_in_cutover_evidence
FAILED tests/test_production_evidence.py::test_enrollment_scoped_and_trigger_required
2 failed in 1.56s
~~~

Ran with temporary local PostgreSQL, MAPLE_TEST_POSTGRES=1, MAPLE_GRAPH_RESTORE=1 and MAPLE_TEST_HARNESS_DRILL=1. The broad run covered tests/durable, tests/test_production*.py, enterprise load, qualification and restore, paired recovery and Studio recovery. During the broad run, the SQL template construction was simplified to combine constant fragments without flagged concatenations and a concurrent proposal test was added. The second result below covers the final code in production evidence and recovery plus durable inventory and evidence. These suites overlap.

~~~text
813 passed in 116.09s (0:01:56)
36 passed in 7.82s
Success: no issues found in 3 source files
~~~

Black, isort, Flake8 and Bandit passed on the final implementation. The independent recheck included the concurrent proposal. The pytest asyncio loop-scope warning is unchanged. The cold restore compared the protected release reference before replaying any submissions. The clean-stop fixture exercises 64 synthetic workflows without a live provider or customer installation. No remote tests or full-rate soak.
