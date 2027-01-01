# Production operations review against 3508561c

**G4 · Code Reviewer · 2027-01-01** · [Brief](../briefs/production-operations.md) · [Plan](../plans/production-operations.md) · [ADR 289](../adr/289-production-operations.md)

**Pass.** No blockers or major findings. Reviewed the working diff and new files for status redaction, withdrawal after provider failures, private manifests, signed batch checks, staged decisions, restore inventory and isolated Studio release sessions. The tests exercise stale revisions, changed grants during a decision, loss of a pilot worker and changed evidence. Browser rendering is covered separately by G5.

**Minor · tools/production_rollout.py · _advance.** The database binds a proposal to the deployment and revision. The campaign pin stays with the host. Preparing the same triage version with a different minimum completion count gave `same deployment: True same campaign: False`. Both decision makers should compare their campaign pins against the same trusted record. The runbook already calls for retaining the pin separately. Explicitly stating this distinction would help operators.

## Local evidence

Initial repository virtual environment without PostgreSQL dependencies gave `27 passed, 13 skipped in 5.01s`. With the local PostgreSQL tools and driver available, the same tests ran twice against disposable databases.

~~~sh
PATH=/private/tmp/maple48/pg/bin:$PATH /private/tmp/maple48/labenv/bin/python -m pytest -o addopts= -q -rs tests/test_production_{admin,health,provider,rollout,evidence}.py
40 passed in 12.27s

PATH=/private/tmp/maple48/pg/bin:$PATH PYTHONPATH=/private/tmp/maple48/deps .venv/bin/python -m pytest -o addopts= -q -rs tests/test_production_{admin,health,provider,rollout,evidence}.py
40 passed in 11.59s
~~~
