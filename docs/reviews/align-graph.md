# Independent G4 source review · 7783d26..d890ea4

**PASS for source merge only** · Code Reviewer · 2026-12-26 · enterprise and startup profiles. No open blockers or majors.

Reviewed the [roadmap](../plans/guardrails-graph-workflows.md) and briefs for guardrail foundation, local and distributed guardrails, integrations, Designer, qualification and enterprise operations. Checked policy typing and deadlines, visit-bound grants, detached workflow state, agent and Connect dispatch checks, guarded lease and intent transitions, synthetic replay, version pinning, quota transactions and incident reports. The opt-in paths retain existing defaults. The packaging change includes the static assets without adding dependencies.

**[MINOR] Open** — [Designer limits](../graph-designer.md#limits-and-recovery) should explain that local simulation cannot verify a durable continuation policy. The Harness runs and resumes locally, whereas the durable worker also calls recover between sequential nodes. With two synthetic nodes a → b → end and only a run.recover denial targeting b, I called Studio's _validate and _replay with empty fixtures and no faults. The result below is consistent with the offline scope. Add a note so users know to verify that rule separately.

```text
{'status': 'completed', 'attempted': ('a:b', 'b:__end__'), 'covered': ('a:b', 'b:__end__'), 'missing': (), 'blocked': (), 'approvals': 0, 'decisions': []}
```

## Local evidence

Selected output from independent runs follows. The broader Python run used the repository defaults including the NATS exclusion. Pytest reported a fixture loop scope deprecation warning. Live PostgreSQL, browser qualification, upgrades and release promotion fall outside this review.

```text
$ git diff --shortstat 7783d26..d890ea4
 137 files changed, 13570 insertions(+), 69 deletions(-)
$ git diff --check 7783d26..d890ea4
$ PYTHONDONTWRITEBYTECODE=1 ../maple-oss/.venv/bin/python -m pytest -p no:cacheprovider -o addopts= -q $(git diff --name-only 7783d26..d890ea4 -- 'tests/*/test*.py' | grep -v tests/durable/) tests/durable/test_guarded_plan.py
313 passed in 1.72s
$ PYTHONDONTWRITEBYTECODE=1 ../maple-oss/.venv/bin/python -m pytest -p no:cacheprovider -q tests/{autonomy,connect,designer,harness,observe,operations} tests/durable/test_guarded_plan.py
================== 2431 passed, 2 skipped in 66.51s (0:01:06) ==================
$ node --test tests/designer/canvas.test.mjs
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 39.16725
```
