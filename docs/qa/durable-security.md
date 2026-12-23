# G5 security review · Durable execution

2026-12-23 · Security Reviewer · Class L · [Contract](../plans/durable-contract.md) · [ADR 172](../adr/172-durable-execution-authority.md)

**G5 security sign-off for the local synthetic pilot.** Reviewed changes from 407e6c8 through fd39f75 and the integrated working tree, including untracked files. Scope is the local synthetic, single-organization pilot. The database owner, worker code, host and configuration are trusted. Runtime callers use separate logins with restricted grants.

## Threats and review

- Protect registrations, payloads, approvals, effect decisions and final results from unauthorized reads, substitutions and stale writes. Consider direct SQL callers as well as Python and CLI callers.
- Reviewed the database adapter, registry, schema, worker, client and durable CLI. SQL arguments are bound. Dynamic routine names and grant principals use restrictive character allowlists. SQL installation reads the packaged schema. Internal transition helpers use caller privileges. Public execution is revoked during installation. Definer routines bind identity to session_user and set a fixed search path. Workspace, version, grant, incarnation and generation checks run inside the database.
- Handler dispatch uses a local callable map. Errors from handlers do not enter the event stream. Status omits payload, key, incarnation and task output. History omits reasons. Result access and preview output can expose supplied data to the requesting user. Use synthetic values only, including in arguments and reasons. CLI arguments can persist in shell history.
- TCP uses the default verifying TLS context. The refusal test covers a server that declines TLS. The separate [loopback TLS drill](durable-tls.md) documents certificate and login checks on one host. The private Unix socket is for a controlled local host. Local trust authentication cannot establish separate human identities when principals share the OS account. Production identity, role provisioning, backup and retention remain deployment responsibilities.

## Findings and independent verification

1. **High, fixed.** An agent could expire while its claim waited for a row lock. The original query filtered for liveness before waiting. On an isolated workspace, the owner held the registration row while a restricted worker attempted a claim during a one-second registration. The owner released it after 1.2 seconds. The authority now checks expiry after locking and rechecks at task transition. Repeated the probe and separately held the row during completion of a task with an otherwise valid 15-second lease.
2. **High, fixed.** The Unix path had no private-directory enforcement. The adapter now rejects relative paths, shared or foreign-owned parent directories and non-socket entries. The deployment must control the full path, including ancestors.
3. **Medium, fixed.** A valid Python list of 250 copies of 1e308 grew beyond the 64 KiB limit when PostgreSQL normalized JSON. Observed before remediation.

```text
input bytes 2000
expanded JSON bytes 77750
```

The authority now checks normalized byte size, depth and numeric range before persistence. A restricted submitter reused the rejected key with a valid input. The worker and operator then attempted the same oversized value as a result and as a reconciliation output. Neither rejection changed its run snapshot.

```text
submission INVALID_JSON
completion INVALID_JSON unchanged True
resolution INVALID_JSON unchanged True
final state needs_reconciliation
```

Initial claim probe output

```text
expired before lock release True
claim returned task True
state running
```

After remediation, three distinct restricted login identities exercised admission, approval and execution. The denial checks compared the run snapshot before and after attempts. Catalog checks counted ordinary tables exposing any worker DML, SELECT, TRUNCATE, REFERENCES or TRIGGER rights, and definer routines lacking the expected pg_catalog, maple_v1, pg_temp path.

```text
self approval FORBIDDEN
foreign workspace FORBIDDEN
worker reading result FORBIDDEN
internal helper FORBIDDEN
independent approval queued
expired before lock release True
claim STALE_AGENT
state queued
```

```text
tables with worker privileges 0
unexpected definer paths 0
completion STALE_AGENT
state after denied completion running
```

Local Python 3.12 with the isolated PostgreSQL fixture, after all three fixes. Pytest also emitted an unset asyncio fixture loop scope deprecation warning.

```text
$ python -m pytest tests/durable/test_authority.py tests/durable/test_registry.py tests/durable/test_cli.py -o addopts= -q
........................................................                 [100%]
56 passed in 1.48s
```

## Dependency and secrets checks

The [dependency decision](../plans/durable-contract.md) covers pg8000 1.31.8. Confirmed this version in the environment and CI lock. The local audit artifact supplied by the integration lead and independent environment check reported the following.

```text
$ cat /tmp/maple-durable-1223/full-audit
No known vulnerabilities found
$ python -m pip check
No broken requirements found.
```

A targeted regex scan covered changed and untracked files and outgoing patches from 407e6c8. Credential candidates in the tree and history were the same synthetic password sentinel used to verify repr redaction. Scanned for token and private key patterns, embedded URL credentials, literal passwords, unsafe execution, deserialization and disabled TLS checks. No live credential or unsafe construct identified. This was a targeted scan, with no gitleaks binary available.

## Integrated verification including statistics

**Pass for the local pilot.** The statistics routine checks the session login's operator grant before reading aggregates. Its static queries scope runs and registrations by workspace and join tasks and events by globally unique run ID. No run identifiers, payloads or credentials enter the nine gauges. The live agent count measures unexpired registrations. Discovery and task authorization still check current grants separately.

In two fresh workspaces, the same client had operator rights in one and only submitter rights in the other. The first call below used the submitter workspace. The remaining calls used the operator workspace. Catalog checks confirmed the routine's fixed search path and restricted execution.

```text
maple_test_client FORBIDDEN
maple_test_worker FORBIDDEN
maple_test_approver FORBIDDEN
maple_test_client {'active_runs': 0, 'live_agents': 0, 'ready_depth': 0, 'expired_leases': 0, 'retry_exhausted': 0, 'awaiting_approval': 0, 'unresolved_effects': 0, 'oldest_approval_seconds': 0, 'oldest_eligible_seconds': 0}
definer, config, public execute [True, ['search_path=pg_catalog, maple_v1, pg_temp'], False]
tables with worker privileges 0
```

Repeated the targeted scan across 42 changed and untracked paths and outgoing commit additions. The sole match in each was the redaction fixture. Rechecked the saved audit result and ran pip check locally. No advisory service was contacted during this verification. The following run emitted the same pytest-asyncio warning noted above.

```text
$ python -m pytest tests/durable/test_stats.py tests/durable/test_authority.py tests/durable/test_registry.py tests/durable/test_cli.py -o addopts= -q
..............................................................           [100%]
62 passed in 1.85s
```
