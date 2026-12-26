# MAPLE engineering controls review · 26 December 2026

**Decision.** Keep the reviewed implementation in private synthetic qualification. The repository contains working controls with uneven coverage. Production-wide enforcement is unverified.

Reviewed local main at 7783d26 and feat/guardrails-graph at 49f3afe. The feature branch was 71 commits ahead with no workflow changes. The local origin/main tracking reference also pointed to 7783d26. No remote refresh, branch protection inspection, external scan or production configuration audit was performed. CI below means a repository workflow invokes the check. Requiring it for merge is a separate administrator setting.

## Findings in priority order

| Priority | Evidence | Required acceptance check |
|---|---|---|
| P0 before enterprise exposure | [Core authentication](../../maple/security/authentication.py) implements JWT and API key handling. The certificate branch uses trusted entries. The generic mutual TLS and OAuth2 methods return NOT_IMPLEMENTED, explicitly expected in [tests](../../tests/security/test_authentication.py). RunServer can operate without a principal on loopback. | Require an authenticated host identity and scoped access for any exposed service. Fail startup when the selected identity method is unavailable. Test anonymous, expired, revoked, wrong-tenant and wrong-scope requests. Keep the local development mode explicit. |
| P0 before relying on operational safeguards | [Operations](../enterprise-operations.md) is feature-branch code. Admission on three hosts requires attachment. Synchronous worker calls require wrapping. The default quota is absent. | Require the production profile to validate the configured authority, admission, audit and telemetry for each protected route. Prove a denied call never invokes a handler. Verify recorder failures separately from mandatory audit failures. |
| P0 before promotion | [CI](../../.github/workflows/ci.yml) and [security](../../.github/workflows/security.yml) cover Python. The reviewed workflows do not explicitly run Web npm audit, the Designer Chrome walk, the upgrade shell rehearsal or a dedicated secret scan. | Require named checks on the exact candidate revision. Test that missing evidence blocks promotion. Verify hosted branch rules and any external secret scanning separately. |
| P0 before real data | [Restore evidence](../restore-evidence.md) and [rollback](../rollback-rehearsal.md) support controlled drills. No production schedule, successful backup age, recovery time or allowed data loss was verified. | Set service-specific recovery time and data loss limits. Restore a recent encrypted backup in isolation, verify receipts, grants, keys, event history and retention, time it, then rehearse rollback. |
| P1 | Contract, performance and accessibility checks do not cover all release surfaces. | Add the merge checks below and document justified exclusions with an owner and expiry. |

## Control inventory

| Practice | Observed implementation and limits | Next enforceable check |
|---|---|---|
| Authentication | See P0. [Connect credentials](../../maple/connect/credentials.py) manage outbound credentials. These do not provide inbound enterprise sign-in. | Verify identity provider configuration and token lifecycle end to end. |
| Authorization | [Roles and policy](../../maple/security/authorization.py), [RunServer scopes](../../maple/autonomy/server.py), Connect grants, database permissions and Designer roles are separate mechanisms. | Run a permission matrix by operation, identity, tenant and resource. Include denial after revocation. |
| Input validation | [Designer](../../maple/designer/server.py) enforces body bounds and strict JSON. [Web](../../apps/maple-web/gateway.py) validates origin, session and content. Coverage varies by host. | Apply a shared malformed-input suite to every API, including oversized requests, unknown fields and duplicate keys. |
| Transactions | [Durable PostgreSQL](../../maple/durable/db.py) checks commit notices and reports uncertain commits. [Observe](../../maple/observe/ledger.py) and [Designer](../../maple/designer/studio.py) use explicit SQLite transactions. | Keep fault injection for write failure, stale claims, crash recovery and ambiguous commit. Retain stable idempotency keys. |
| Automated testing | Python matrix, live broker lane and [durable qualification](../../.github/workflows/durable.yml) exist. Durable rejects empty or skipped runs. Coverage is reported without a repository-wide minimum identified here. | Add critical-path coverage gates, reviewed skip accounting and browser, Bot and package checks. |
| Secrets | [Vault](../../maple/connect/vault.py) resolves secrets without caching. Connect supports rotation and revocation. Designer session URLs are credentials. | Scan commits and artifacts, test rotation and access loss, redact logs and avoid capturing session links. |
| Dependencies | pip-audit, Bandit, pinned action revisions, [durable lock](../../tools/durable-ci.lock) and Web lockfile exist. | Audit all application dependency sets, build a release inventory and enforce a refresh deadline. |
| Caching | [S2](../../maple/adapters/s2_adapter.py) rebuilds local state from a log. [Task optimizer](../../maple/task_management/performance_optimizer.py) exposes TTL and cleanup. The reviewed optimizer has no evident result-cache population or lookup path. | Require cache ownership, isolation, invalidation, size bounds and measured benefit for each use. Keep secrets and authorization decisions outside generic caches. |
| API documentation | [API reference](../api-reference.md) says 2.1.0 while [package](../../maple/__init__.py) says 2.2.0. CI checks README section presence. No tracked OpenAPI document was identified. | Verify version alignment, executable examples and schema compatibility for HTTP routes. |
| Backup and recovery | Restore comparison, custody and failover exercises exist. Local evidence cannot establish production recoverability. | Require successful scheduled restore evidence covering PostgreSQL, SQLite, artifacts and external key dependencies. |
| Rollback | [Feature-branch rehearsal](../graph-qualification.md) restores prior clients while retaining the upgraded database and guarded receipts. | Require the exact previous and candidate artifacts, a drain procedure and reconciliation checks before exposing traffic. |
| Security testing | Negative permission tests, redaction and failure tests, dependency scanning, static analysis and independent reviews exist. | Add a required security regression suite for each service. Track scanner coverage and unresolved findings. |
| Logging and monitoring | [Observe](../observe.md), audit trails and component metrics exist on main. Feature adds structured logs, correlation, Prometheus counters, optional trace export and snapshot SLOs. | Exercise an actual collector, scheduled checks, alert delivery, redaction and time-based expiry. |
| API rate limits | [Connect](../../maple/connect/resilience.py) and Web have local controls. Feature adds [SQLite](../../maple/operations/quota.py) and [PostgreSQL](../../maple/operations/shared.py) weighted budgets. | Test every route under contention and dependency loss. Shared gateway identities do not prove per-user limits. |
| Error handling | Result, domain errors, circuit breakers and [safe request classification](../../maple/operations/runtime.py) coexist. HTTP bodies retain legacy formats. | Require stable error mappings, deadlines and explicit retry safety. Never replay uncertain side effects automatically. |
| Database migrations | Durable installer applies additive SQL transactionally. Schema versions and migration practices differ by store. | Check ordered upgrades, repeated application, interrupted upgrades and prior-client compatibility for every persistent store. |
| Performance | [Performance workflow](../../.github/workflows/performance.yml) measures message creation and Result operations on main and weekly. | Gate representative workflow latency, throughput, memory, database contention and saturation on stable runners. |
| Accessibility | [Designer walkthrough](../../tests/designer/browser.mjs) exercises keyboard, focus and narrow layouts. Web also has browser tests. | Require browser automation and accessibility scans, plus manual assistive technology verification before release. |
| Compatibility | [Package metadata](../../pyproject.toml) permits Python 3.8 and 3.9. Core CI tests 3.10–3.12. Some durable paths require newer Python. | Publish a supported-version matrix and validate it against packaging and CI before changing compatibility promises. |

## Evidence from this review

The local code graph tool was unavailable. Used Python import analysis, direct source review, workflow inspection and focused tests. The test environment used a disposable socket-only PostgreSQL cluster with MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL enabled. No code or workflow was changed. Output excerpts follow.

```text
$ git rev-list --left-right --count main...49f3afe
0	71
$ python -m pytest -q -o addopts= --tb=short tests/operations tests/durable/test_operations.py -rs -p no:cacheprovider tests/security tests/connect/test_credentials.py tests/connect/test_vault.py tests/designer/test_server.py tests/durable/test_{guard_authority,restore_evidence,rollback,custody,failover}.py tests/autonomy/test_server.py
509 passed in 41.43s
waiting for server to shut down.... done
server stopped
$ node tests/designer/browser.mjs
Designer browser walk passed
$ python tools/check_readme_sections.py
README has all 5 required sections
```

The existing pytest-asyncio fixture scope warning remains. The earlier [full qualification](../qa/enterprise-operations.md) recorded 5,027 passed and seven skipped. The focused tests overlap that total. This is an engineering review of selected paths, not a certification or external penetration test.
