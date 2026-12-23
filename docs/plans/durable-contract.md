# Durable execution implementation contract · v1

Order approved 2026-12-23. Branch feat/durable-runtime. Use Python 3.11+
for the optional durable extra. Preserve the existing base install. Graphify
is unavailable. Direct inspection found separate local stores and no
distributed state authority. See ADR-172.

## Discovery

PostgreSQL owns expiring worker registrations scoped by workspace and
agent ID. A registration has a random incarnation and declared capabilities.
A competing live incarnation cannot steal, renew or withdraw a record.
Discover by capability with deterministic bounded results. Worker claims
must verify a live registry incarnation and capability inside the authority.

## Cross-host enforcement

CISO design co-sign for synthetic single-organization use. Unix socket
access requires a protected directory. Remote PostgreSQL uses certificate
and hostname verification with no plaintext fallback. Map session_user to
workspace and role inside restricted SECURITY DEFINER routines with a fixed
search path. No table rights for callers. Migrator owns schema maple_v1 and
explicitly provisions grants. Roles are submitter, worker, operator and
approver. Worker grants are limited to a capability, approval must be
independent of submitter. NATS presence never grants a privilege. Existing
unsupported SecurityConfig controls stay refused. Verify with distinct login
identities and denial probes. No new credentials, remote service or exception.

## State

Head of Data design co-sign for a disposable synthetic test database.
Version 1 tables hold membership, registrations, immutable workflow plans,
runs, step attempts, effects and ordered events. Runtime owns schema and
transition validation, operator owns retention. No personal data, secrets
or live business actions. Retain test rows through verification within the
private lab only. No destructive purge. Real deployments require an explicit
retention and backup policy before real data. Keep raw inputs out of events.
A new deployment uses explicit migration, never an import side effect.

## Frozen Python contracts for parallel work

- maple.durable.db defines Database.from_env(), Database.call(name, *args)
  returning one JSONB value, Database.install(), Database.grant(principal,
  workspace, role, capability='') and DurableError with string code.
  MAPLE_PG_USER, MAPLE_PG_DATABASE, MAPLE_PG_SOCKET or MAPLE_PG_HOST,
  MAPLE_PG_PORT, MAPLE_PG_CA, MAPLE_PG_PASSWORD. SQL routines in maple_v1
  receive text arguments and raise P0001 with stable uppercase error codes.
  SQL helper maple_v1.allowed(ws, role_name, capability_name default '')
  checks session_user. Python installation takes trusted SQL from each module.
- maple.durable.registry defines Registry(db, workspace), register(agent_id,
  capabilities, ttl=30) returning an incarnation string, renew(agent_id,
  incarnation, ttl=30), withdraw(agent_id, incarnation) and discover(capability,
  limit=100) returning list of dicts. Module constant REGISTRY_SQL includes
  table maple_v1.agents(workspace text, agent_id text, incarnation text,
  principal text, capabilities text[], expires_at timestamptz) and routines.
- maple.durable.client defines DurableClient(db, workspace) with submit(key,
  workflow, version, payload, steps), status(run_id), history(run_id),
  result(run_id), cancel(run_id, revision, reason), approve(run_id, revision,
  reason), revoke(run_id, revision, reason), resolve(run_id, revision,
  reason, output). JSON-compatible return values. Steps are consecutive
  groups of one or more parallel actions. Each action is an object with
  name, policy (pure, keyed, opaque), optional approval boolean. Capability
  is workflow@version. A run is an object including run_id, state, revision.
- maple.durable.worker defines DurableWorker(db, workspace, agent_id,
  workflow, version, handlers, lease_seconds=15) as a context manager with
  run_once() returning bool. Handler signature (payload, prior, effect_key)
  returns a JSON-compatible value. prior is the most recently committed
  group's outputs keyed by name. Handlers are local, allowlisted callables.
  No user code inside transactions. Unknown outcomes halt unsafe work.
- maple.durable.cli.main(argv) returns an exit code. The top-level CLI
  delegates the durable command only. Include a synthetic echo handler
  worker, no dynamic code imports. Throw DurableError on typed failures.
