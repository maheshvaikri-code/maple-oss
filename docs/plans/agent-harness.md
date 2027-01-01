# Agent Harness integration contract

Local Python package maple.agent_harness with sibling internal modules. Keep __init__.py importable during parallel work. No dependencies. Tests under tests/agent_harness. Errors use ValueError for malformed input, PermissionError for authorization, LookupError for missing and RuntimeError for conflicts. No raw errors in browser responses.

## Execution · 81–84, 86, 88

_engine.py supplies Engine(routes, skills, hooks=(), context_bytes=2048). routes is an ordered tuple of (route_name, factory) pairs. factory() creates a fresh trusted AutonomousAgent. skills maps specialist name to a trusted callable (goal: str, memory: str) -> str returning bounded supplemental instructions. hooks are predicates (stage: str, specialist: str, text: str) -> bool at input, context and output. Fail closed on exceptions. Engine.step(specialist: str, goal: str, history: list[str]) -> dict with exactly text (str), route (str), tokens (int), attempts (int), dropped (int). Use native pursue_goal with bounded working context and deterministic whole-entry compaction. Route fallback only on explicit pre-execution unavailability, never after invoking an agent. Require per-agent token limit and safe tool configuration for trusted factories. Model and plugin code remain host trusted. Unit-test real AutonomousAgent, handoff context, route limits, policy denials, unknown outcomes and malformed values.

## Journal · 87–89, 91

_journal.py supplies Journal(path: pathlib.Path) using an existing private POSIX parent and new or existing owner-only regular SQLite file. Each method opens its own connection. Strings for tenant, actor, specialist, route and request keys are nonempty ASCII labels [a-zA-Z0-9_-] up to 64. uid = UUID hex. goal up to 1024 UTF8 bytes. team is list[str], 1..8 entries. Methods positional.
submit(tenant, actor, key, goal, team, budget, reserve, parent=None) -> detail. budget and reserve positive ints <=1000000. Idempotent by tenant actor key plus fingerprint. Parent if given must be completed and same tenant, same actor. Always start fresh.
claim(tenant, uid, revision) -> detail only for exact current revision. Atomically mark queued as running and reserve one step cost or mark failed on exhaustion. No re-claim of running.
finish(tenant, uid, revision, result) -> detail. Only exact running revision. result is Engine.step dict, text max 4096 UTF8 bytes. Reject malformed or over-reserve. Refund unspent and record frame. Queue successor or mark review after final step.
fail(tenant, uid, revision) -> detail. Mark running as held, keep reservation. Never retry.
decide(tenant, actor, uid, revision, approved) -> detail. Review to completed or denied, different actor, exact revision, concurrent decisions mutually exclusive.
get(tenant, uid) -> detail. history(tenant) -> list of latest 50 details newest first.
Detail JSON keys id, actor, goal, team, budget, reserve, spent, parent, status, revision, reviewer (str or None), frames (ordered list of result dicts). Status queued/running/review/completed/denied/held/failed. Increment revision on each transition. Test races, invalid requests, isolation and restart. Caller binds role and tenant. No automatic expiry or leasing.

## Studio · 90

tools/studio/agents.{html,css,js} assets served as /, /agents.css and /agents.js. Parent builds gateway. Same-origin JSON POST /api/exchange body {code} -> {token,actor,tenant,role}. Bearer token for all other POST. /api/list {} -> {runs:[detail,...]}. /api/submit {goal,key} -> detail. /api/step {id,revision} -> detail. /api/branch {id,key} -> detail. /api/decide {id,revision,approved} -> detail. /api/logout {} -> {ok:true}. Errors use HTTP status, no body required. Keys crypto.randomUUID(). Goals exact choices 'Review delivery', 'Review billing', 'Review access'. Roles runner (submit, step, branch own completed), reviewer (approve/deny review), both can list and inspect replay. No automatic dispatch. In-memory credentials, preserve keys on lost replies. Test with pinned Playwright in apps/maple-web/tests/agent-harness.mjs reading JSON {origin,codes:{alice,robin}} from stdin, Chrome channel, MAPLE_AGENT_SHOTS directory. Verify complete flow and design matrix. Parent supplies live driver.

## Host · 81, 85–86, 88–92

Parent composes AgentHarness with role-bound handles, journal, supervisor, revision checks, audit projections, safe workspace, deterministic local providers and Studio server. Include crash and load tests, operational guide and evidence. Verify unchanged test harness. No external release.

### Integration decisions

The approved Python entry points are AgentHarness and RouteUnavailable in maple.agent_harness. Bind grants at construction and resolve principals on the trusted host. Do not accept team, tenant, role or budget through a browser. Engine.step receives the per-turn reserve and refuses an agent with a larger token ceiling. Pin each journal to the host's declared registration version and team configuration. Reject reopening with a different policy. The built-in synthetic route uses an isolated provider factory and no tools. The sandbox runs a fixed system word counter against a bounded temporary file with no shell. The browser cannot supply executable arguments or file paths.
