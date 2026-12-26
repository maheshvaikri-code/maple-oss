# G5 security review of enterprise governance

**Local engineering sign-off for f7f8e00..d86ef3e.** No blocking security findings against the [brief](../briefs/governance.md) and [plan](../plans/governance.md) under the [ADR 227](../adr/227-governance.md) trust assumptions. Current dependency advisory evidence remains required before release.

## Admission and evidence

- Verified identities must match the configured tenant. One grant must cover the subject, client, purpose, role and clearance for an exact method, route and scope. The base policy independently checks reviewer assignment. The policy checks expiry and version again after recording. A committed allow can precede a refusal if either changes during the write. Reconcile dispatch separately.
- The host must bound the assignment callback and maintain current versions across restarts. Policy replacement is local to an instance. Provider failures deny admission without exposing callback details.
- A host-selected private path, bound SQL parameters, schema and settings checks, and a one-second SQLite lock timeout protect journal access. Purge and capacity checks share the write transaction. A full or unavailable store blocks admission. Rate-limit upstream to prevent repeated denials from exhausting capacity.
- Actor and resource tags use separate HMAC domains and include the tenant. Restrict journal access and backups because the tags are linkable and a local operator can replace the file. The report exposes only aggregate counts and fixed categories.
- CI quotes the temporary report path and checks named cases using the existing bounded local XML reader. No new dependencies, dynamic code execution, TLS relaxation or secret logging were introduced.

## Local evidence

Used /tmp/maple-durable-1223/env/bin/python with -m pytest -o addopts= -q on the managed policy, journal, report and managed listener test modules. Pytest emitted the existing asyncio fixture loop scope warning. Ran tools/check_secrets.py with the full base SHA and applied its has_secret patterns to tracked and nonignored regular working files. Bandit covered all three new runtime modules. Ran pip check and pip-audit --dry-run --local for offline inventory only. No advisory service was queried.

```text
27 passed in 0.50s
Secret scan clean across 5 commit(s).
working files 2279 matches 0
No issues identified.
No broken requirements found.
INFO:pip_audit._audit:Dry run: would have audited 91 packages
```
