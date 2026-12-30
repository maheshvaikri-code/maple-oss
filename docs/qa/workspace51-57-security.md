# Workspace 51–57 · G5 security review

**Signed off for the private synthetic lab only** at 24e6deba..1dda1eda under the amended plan and ADR 264. No blocking findings within that boundary. The trusted local account can see every temporary credential and owns the database. Keep the launcher output private. The operator credential separates application roles within this exercise. It cannot constrain the database owner.

## Security findings

- The assets are tenant reservations, durable evidence, credentials and saved topics. Unauthorized closure, replay of an uncertain effect and cross-tenant disclosure are the principal risks at the CLI, local file and gateway boundaries.
- The operator command requires the named socket database, synthetic identity policy and a separate tenant capability. Database connection checks include private parent permissions and socket type. Enrollment stores digests of random 32-byte keys. The CLI reads the key privately or via stdin. Comparison uses compare_digest. The HTTP change only translates a closed submission into a conflict.
- SQL uses bound values and fixed identifiers. The transaction locks the tenant and run, checks the principal, workflow plan, version, exact reservation, actor, revision, terminal status and lease, then inserts a protected receipt and removes the matching reservation. The admission trigger rejects reuse. Neither closure nor inspection invokes inference or reconciles the durable outcome. The tests exercise contention, wrong roles, redaction, independent blue admission, replay through both gateways and one simulated opaque call.
- Graph labels use pinned stages and database-constrained states. Reports omit payloads. Offline routing uses validated identifiers and fixed topics in the existing locked, size-limited private store. Quality checks return fixed classifications and have no authorization role. Scale probes require the exact loopback origin before sending keys. The trial emits aggregates. Subprocess tests use argument vectors and deadlines. No new shell evaluation or unsafe deserializer found.
- Pattern scans covered added lines across the commit range and tracked plus nonignored working files. No credential found. The three working-tree matches were two existing private-key header assertions and an example AWS identifier. No dependency manifest or lock changed.

## Local evidence

Selected output from this review follows. Pytest also emitted the pytest-asyncio fixture scope deprecation warning.

```text
$ python -m pytest -q -o addopts= tests/test_workspace_operations.py tests/test_workspace_routes.py tests/test_workspace_quality.py tests/test_workspace_scale.py
..............................................                           [100%]
46 passed in 15.33s
$ python -m pip check
No broken requirements found.
$ python -m pip_audit --version
/tmp/maple48/labenv/bin/python: No module named pip_audit
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
```

Current advisory coverage remains unverified. Package consistency and the offline npm cache provide limited evidence. Run connected security CI before any external release. No external hosts, production deployments or live models were used.
