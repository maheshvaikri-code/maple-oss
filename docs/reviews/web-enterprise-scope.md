# Web Fleet scope audit · 30 December 2026

[ROLE: Project Reviewer] · Class L · G6 entry **held**

I compared `5824368a..6fe55a54` with the [brief](../briefs/web-enterprise.md), [plan](../plans/web-enterprise.md) and [ADR 267](../adr/267-web-enterprise.md). The local features have executable coverage across phases 66–80. Firefox qualification remains open. No scope waiver or external release is authorized.

## Acceptance evidence

| Phase | Evidence inspected | Assessment |
|---|---|---|
| 66 | Applications workflow, tools/check_web_runtime.sh, test_web_runtime_gate.py, tests/web_qualification.py and isolated run output | Existing application checks retained. Four gate tests passed. The isolated run exercised PostgreSQL, portal, model, Observe, outbox, networks, Bot, collector, HTTPS and extension. Full launcher acceptance depends on the engine matrix. |
| 67 | test_fleet_access.py and test_fleet_gateway.py | One-use sign-in, tenant and role limits, quota and revocation covered. Grants belong to the disposable host. |
| 68–71, 75 | test_fleet_runs.py, including test_restart_review_branch and test_decision_and_job_share_snapshot | New workers recover checkpoints while the database survives. Self-review, stale decisions and conflicting requests are rejected. A branch requires fresh review. Uncertain work stays held. Closing the lab discards its database. |
| 72–73, 79 | test_fleet_skills.py, gateway tests and Fleet trial | Registered offline workflows use synthetic Connect reads, bounded token estimates and run-linked evaluation. Operator actions include revision-checked pause and resume, audit, event export and revocation. |
| 74, 76–78 | fleet-consumer.ts, SDK and pack tests, engines.mjs, fleet.mjs and Playwright screenshot contact sheet | Private SDK and Studio cover queue, inspection, exact approval, changed inputs, denial and comparison with the parent. Screenshots show light and dark layouts, narrow columns, reviewer and operator controls. Chrome and WebKit Fleet results are recorded below. Firefox remains unverified. |
| 80 | releases.test.mjs and releases.mjs | Signed static Web snapshots use an independent public key pin. Tests exercise switching, rollback, tampering and contention. Rollback covers the deploy.mjs site inventory only. |

The [code review](web-enterprise.md), [independent QA](../qa/web-enterprise-independent.md) and [security review](../qa/web-enterprise-security.md) record fixes and rechecks for inconsistent reads, API typing, worker readiness, retry recovery and operator attribution. The diff preserves package versions and extension permissions. Shared gateway changes enable opt-in exchange. No new dependency, live identity, production integration or publication was found.

## Evidence and exit conditions

Selected output from the integration runs and the Firefox launch probe, inspected separately. These excerpts do not represent one successful full run.

```text
120 passed, 101 subtests passed in 7.72s
ℹ pass 111
ℹ fail 0
chromium fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
webkit fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
browserType.launch: Timeout 45000ms exceeded.
```

The Firefox probe timed out before page load. Keep the required check enabled and obtain successful comparison and Fleet runs on the pinned Firefox build before signing G6. Run the complete launcher on the candidate and retain the output. The reviewed commit predates the user guide, README update, changelog and final QA record. Confirm those artifacts and a clean tree at closeout. The local scope review grants no production clearance.
