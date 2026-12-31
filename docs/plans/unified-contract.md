# Studio ecosystem integration contract

The operator approved authenticated local Studio, API and CLI controls using disposable synthetic data, offline execution and reversible lab changes only. No hosted action or publishing is included.

## Authority

Use the existing session at its exact 127.0.0.1 origin. Derive tenant, workspace and effective role server-side. Allow only a normal StudioData binding. An MFA read grant stays read-only. An administrator, standalone reporting listener or dedicated debugger cannot inherit a lab. Do not accept a URL, file path, credential, identity, grant or execution handler in a command. No service-to-service token forwarding. Keep policy publication, workflow approval and uncertain effects on their original paths. The new application tests stop before independent review.

## Payloads

Use POST /api/ecosystem with an empty JSON object for discovery. Reply with tenant, workspace, role, lab, components and, for lab sessions, revision, audit and settings. Only authors see private intelligence and exercise state. Entries contain a local target and/or standalone instruction. A target is a navigation affordance. Its presence cannot certify backend health.

Lab commands use the exact envelope below. Clients must use the revision from the most recent discovery result. A successful reply is a fresh snapshot plus result. A conflict requires inspecting a fresh snapshot before submitting an intentional new command.

```json
{"revision":0,"op":"run","fields":{"topic":"access"}}
```

The launcher is python -m tests.studio_lab --unified. The CLI is python -m tools.studio_ecosystem --port PORT with the key read privately. With no action the CLI reads discovery. Commands take --op OP --revision N and a fields JSON object on standard input. Keep secrets and free text out of argv. CLI connections are local, direct and never redirected.

## Verification matrix

- 127–130 and 146. Inventory all 50 areas and verify each declared navigation target. Compare access for author, reviewer, managed reader and standalone modes. Reject origin, bearer, scope, shape, path and revision tampering. Check CLI parity.
- 131–136. Configure an offline model and agent, roll a template forward and back, ingest an example, run against citations and recover a scoped memory. Reject an invalid template without changing state. Ensure review visibility excludes author content.
- 137–142. Navigate from the catalog into the real Workbench, use the disposable graph, evidence and connector profiles, run a bounded pool placement and failover, replay and branch an offline checkpoint, then compare. Verify application fixtures, harness review withholding and independent launches.
- 143–145. Keep author and reviewer independent. Inspect aggregate action history. Check synthetic limits, secret metadata, environment and backup verification without exporting values. Never apply a production manifest or replace a live database.
- 147–150. Exercise Playwright keyboard access, light and dark themes, mobile, zoom, reduced motion, failures and stale writes. Test concurrent revisions, lost replies, payload limits, typed validation and recovery. Report what ran, assumptions, exclusions and regressions. Roll back by ending the lab and restoring the previous checkout. No existing service or schema migration.
