# Time Travel implementation contract · ADR 265

User approved opt-in Python API and an authenticated local Studio debugger for synthetic runs with offline branches only. Keep browser SDK unpublished at 1.0.0. No external calls, live model, public deployment, new dependencies or changes to existing durable data. POSIX lab from a checkout. No multi-host claim.

## Shared record format

All interfaces use JSON-safe dictionaries, lists, strings, bounded integers and null. Names below are exact. Tenant is red or blue. A record has exactly the following keys

- id — lowercase canonical UUID string, also the native durable run ID for the original
- parent — null for original or parent UUID
- fork — null for original or zero-based checkpoint index copied through (0, 1 or 2)
- digest — 64 lowercase hex, immutable identity covering everything except digest
- frames — list of four cumulative frames, each exactly {stage,state}. Stages in order are request, offers, selection, draft. State keys grow cumulatively.
- settings — {budget,days,agent,model}, effective final parameters. Integer dollar budget 100–10000, integer maximum delivery days 1–30. Agent is "value" or "speed". Model is "brief" or "detailed". Original settings are 1200, 7, value, brief.
- review — "recorded" for original (historical fixture review only), "required" for every branch. No approval authority or effect execution in this profile.

State at request has budget, days. Offers adds offers (three fixed synthetic objects, each {supplier,price,days}, distinct prices and delivery, including at least two eligible by default, value and speed select differently). Selection adds agent, selected (an offer or null). Draft adds model, draft (text), promptTokens, completionTokens (nonnegative simulated integers). Changes to budget/days are legal at 0 and 1, agent at 0 and 1, model at 0, 1 and 2. Fork preserves all frames through selected index exactly. Changes apply only to subsequent frames. Nested forks derive effective settings from the selected checkpoint plus original parent settings for still undecided fields. A caller must supply at least one changed legal value. Branch request key is a fresh lowercase canonical UUID. Only direct comparisons to the source parent are shown in Studio.

## A · checkpoint index, replay and lineage

maple/timetravel/_store.py defines Journal(db: maple.durable.Database, tenant: str), requires db.user owner, db.database maple_time_travel, private Unix socket only, no TCP. Methods install() idempotent, capture(run_id, frames, settings) -> record, get(run_id) -> record, history() -> list of records original first, replay(run_id,index) -> detached frame including state (0..3), branch(parent_id,digest,index,changes,request_id) -> record. DB-backed append-only transactional storage. One original and at most 32 branches per tenant, exact retry returns same, conflicting reuse rejected. Use one locked transaction to check source and request identity, validate payload, build branch, persist lineage. No external actions. Use indexed PostgreSQL storage, check digests, bound sizes, reject tampering. Replay and reading must never execute a handler. Only branch may invoke offline fork builder. No untrusted callbacks. Raise ValueError for invalid parameters, LookupError for absent source, RuntimeError for integrity, stale, capacity, disabled or conflict. Database errors may propagate DurableError. Test independently with isolated Postgres. Use lazy imports of the functions in B as needed.

## B · offline workflow and Observe

maple/timetravel/_scenario.py defines DEFAULTS dict, STAGES tuple of four names, step(stage,prior,settings) -> cumulative state dict (prior is previous state or {}), validate(frames,settings) -> None (structural checks, strict types, exact schema and allowlists, no stepping or calling handlers on reads), fork(frames,settings,index,changes) -> (new_frames,new_settings). Validate before forking. Reject invalid inputs via ValueError. No input mutation. Use native MAPLE Workflow or Graph for offline suffix execution. Real Durable workers call step separately to record original (parent implements). No arbitrary code, network, connectors or stored approvals. maple/timetravel/_compare.py defines compare(tenant, left, right) -> {baseline,candidate,delta,reusedStages}. left/right are records. baseline and candidate each {supplier,price,days,eligible,tokens,costNusd,newTokens,newCostNusd}. supplier string or null, price/days integer or null, eligible boolean, others integers. delta has price,days,tokens,costNusd each signed candidate minus baseline, null if unavailable. reusedStages integer. Replaying identical record contributes zero new usage, comparing a direct branch charges only simulated suffix. Use MAPLE Observe analytics and explicit synthetic rates. Test independently.

## C · browser

tools/studio/travel.html, travel.css, travel.js served at /, /travel.css, /travel.js in a dedicated StudioServer listener. Single authenticated user bound to tenant, private key pasted into form. Never store or log key. JSON POST only, Content-Type application/json, Authorization Bearer, same origin. /api/snapshot {} -> {tenant,runs:[records...]}. /api/replay {id,index} -> {frame}. /api/branch {id,digest,index,changes,requestId} -> {run,comparison}. /api/compare {left,right} -> comparison. Use crypto.randomUUID() and same requestId for identical retry after ambiguous error. 400 invalid, 403 denied, 409 stale or conflict, 503 unavailable. Display timeline with state at selected point, immutable baseline, intentional fork controls with clear offline effect boundary, branch lineage and comparison. Never use browser to render arbitrary HTML. Verify with Playwright. Parent supplies server and launcher after packages land. For integration test use python -m tests.time_travel_lab printing one line JSON {url,key} red then wait for Enter; no secrets in output or screenshots.

## Integration

Parent owns maple/timetravel/__init__.py, native durable adapter, server wiring and lab, integration tests, docs and CI. Bind read paths and branch requests to one tenant and trusted local credentials. Source can only enter public API by reading a matching completed durable fixture. Test concurrent gateway submission, worker loss, exact replay after restart and immutable originals with real PostgreSQL. Review with fresh contexts.

## Integration details

The opt-in API is maple.timetravel.TimeTravel(db, tenant). It exposes install(), capture(run_id), history(), replay(run_id, index), fork(run_id, digest, index, changes, request_id) and compare(left_id, right_id). Take source data only from the completed procurement fixture in maple_time_travel. A dedicated synthetic reviewer on a separate database login approves the original draft stage through DurableClient. Capture verifies the pinned plan, completed task outputs, approval and ordered event evidence. The journal stores the original result and requires a new review for every offline branch. A re-opened investigator connects to the same private database without resubmitting work.

The dedicated management listener uses StudioServer request validation, a tenant-bound source, loopback, no-store and a fresh bearer key. Serve only the three debugger assets and four scoped API routes. No credentials in URLs or screenshots. Keep all other management profiles unchanged. Validate offline replay even while workers are unavailable.

Phase 65 uses disposable PostgreSQL, separate worker processes, one forced exit after a claim and lease recovery by a fresh worker. Exercise a restarted reader, simultaneous fork attempts, competing credentials, malformed requests, source integrity and teardown. Use the existing application CI job for PostgreSQL and Playwright coverage. Report local results separately from unexecuted hosted CI.

## Native fixture binding

After package review, split integration into a native Python adapter and Studio listener. The parent owns end-to-end qualification and reconciles the two. The public TimeTravel methods above are implemented in maple/timetravel/__init__.py. In that module define private _WORKFLOW="procurement", _VERSION="1", _PLAN=[[{"name": stage, "policy": "pure", **({"approval": True} if stage=="draft" else {})}] for stage in STAGES]. Submitter and worker user owner, synthetic approver travel_reviewer. The submission key is procurement-original, payload is exactly _scenario.DEFAULTS. Worker outputs are cumulative states (no wrapper). Capture checks approved history, task and definition binding. The lab can import these private constants.

tools/_studio_travel.py defines TravelReader inheriting tools._workspace_team.Reader, constructed TravelReader(TeamStore(db),tenant). Use self.store._db in this isolated profile only. Handle authenticated, strictly scoped routes and assets through tools/management_studio.py. tests/time_travel_lab.py owns cluster() context yielding Database, seed(db,tenant,*,crash=False) returning original record, server(db,tenant) returning unstarted StudioServer. Single-host subprocess workers with limited timeouts. See tests/test_time_travel.py for acceptance tests.
