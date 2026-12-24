# G4 code review · Two-host qualification

Code Reviewer · 2026-12-23 · `7ab8407..28cd905`
[Brief](../briefs/two-host.md) · [ADR 180](../adr/180-two-host.md) · [Plan](../plans/two-host.md)

**Pass for K1 and K2.** No findings. The two-host exercise leaves the
three-host preflight intact. K3 and K4 require separate operator evidence
for Linux, authentication, restart, resource use and teardown.

## Scope and findings

- K1 searches both 17 locations before 18. Each candidate needs four
  matching binaries in one directory. The report check still requires
  three distinct roles and hosts and exact Linux version and architecture
  agreement. Tests cover both new paths and mixed major and minor versions.
- K2 uses existing Exchange operations and grants. The CLI checks login
  before submission, compares the complete pending request before reply
  and checks the complete echo as the sender. SQL scopes the operation to
  the authenticated session. Tests use separate processes, check rejected
  operations leave pending state intact and confirm replay returns the same
  ID without a second pending request. Diagnostics use bounded codes.
- The guides describe setup, input constraints and failure handling.
  No SQL, dependency or service configuration changes appear in the diff.
  Changelog and release checks remain with the parent task.

## Local evidence

Ran the disposable PostgreSQL and loopback NATS harness with NATS port
24621. The harness ran the following command in its isolated environment.

```sh
python -m pytest tests/harness/test_drill.py tests/durable/test_site_exchange.py tests/durable/test_site_workflow.py tests/durable/test_site_handoff.py tests/durable/test_archive.py tests/test_site_preflight.py tests/durable/test_audit.py tests/durable/test_reconcile.py tests/durable/test_identity_drill.py -q -o addopts= -rs --tb=short
```

Output excerpt following a pytest-asyncio fixture loop scope warning

```text
........................................................................ [ 80%]
.................                                                        [100%]
89 passed in 12.46s
waiting for server to shut down.... done
server stopped
```

```sh
git diff --check 7ab8407..28cd905 && echo 'No whitespace errors'
```

```text
No whitespace errors
```

Ruff was unavailable in the local test environment. This review makes
no independent lint claim.

```text
/private/tmp/maple-durable-1223/env/bin/python: No module named ruff
```
