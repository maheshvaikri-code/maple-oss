# Implementation and qualification

1. Establish actual crash behavior with independent OS processes and PostgreSQL. Stop the test worker inside a handler and verify pure recovery versus effect reconciliation.
2. Freeze the runtime interface after approval. Bind exact graph, policy and implementation revisions. Discover queued work without listing unrelated workspaces. Provide supervised operation independent of open browser sessions.
3. Integrate registered plans and status into Studio with explicit configuration. Keep synthetic and durable commands independent.
4. Verify scoped access, approval races, restart, uncertainty, UI behavior and rollback on local disposable resources. No external release.

## Host contract

Use maple.durable.graph_runtime.Deployment(document, workspace, version, implementation) where document is a detached Studio graph, policy, positions and effects. Rebind only the Studio tenant to the authenticated workspace at explicit registration. Fail on a foreign tenant. Validate graph and policy before any I/O. Bind the immutable implementation identifier to the PostgreSQL plan fingerprint. Only trusted operator code supplies a handler mapping. The browser never selects code or changes deployment configuration.

- Deployment exposes plan (GuardedPlan), capability, workspace, implementation, document (detached copy) and define(owner). A separate install_dispatch(owner) adds the optional polling routine after Database.install and before Database.grant. No modification to the sealed baseline migration.
- serve(db, deployment, agent, handlers, stop, *, lease=30, interval=0.5, max_steps=None) registers with a bounded TTL. It discovers eligible run IDs in PostgreSQL, performs individual fenced transitions until stopped or bounded and withdraws on clean exit. Multiple processes may serve the same capability. Never auto-approve or retry a handler outside the authority.
- Studio uses an explicitly attached fixed-scope catalog only. A persistent author may submit a selected pre-registered version and read its own run. Production reviewers remain read-only here. A separate authenticated PostgreSQL approver grants an exact request via the trusted host. Review grants and resolution are unavailable to the page. The lab can run without this catalog.
- Status projection excludes inputs, raw checkpoint values, intents, reviewer tokens, actor names, error details and credentials. Bind a retry to the same run ID. Use read-only progress updates while the page is open. The worker keeps running after disconnect. Distinguish active, waiting for independent review, expired work awaiting reconciliation, closed, failed and complete.

## Integration specification

The server selects deployments by capability. The deployment owns the canonical graph name, workspace, policy, effect declarations and implementation revision. Require a matching plan fingerprint before dispatch. A handler image is trusted infrastructure, so the operator must verify the code revision independently. Prohibit executable paths in graph documents. A label alone is not binary attestation.

| Operation | Principal | Input and outcome |
| --- | --- | --- |
| Enumerate deployments | Authenticated member of configured scope | Return redacted catalog labels and typed input names |
| Submit | Dedicated submitter | Stable run ID, selected capability, validated inputs. Repeated identical requests reuse the receipt. |
| Inspect | Original submitter or independent authorized reviewer | Project, capability and run ID. Return generation, stage, state, next task and bounded event metadata. |
| Poll | Registered worker | Discover eligible IDs only after checking workspace, capability, plan fingerprint and registry incarnation |
| Decide | Independent database approver | Grant exact request once with a bounded lifetime and recheck authority on use |
| Reconcile | Independent operator | Require an external evidence reference. Close uncertainty without invoking the same handler. |

Use isolated credentials for the release owner, submitter, workers, reviewers and operators. Do not start workers in a web request. A persistent worker is managed by an operator supervisor. Stop on pin mismatch, grant withdrawal or authority loss. Never retry unconfirmed external work from a generic exception handler. Restart from the database after a bounded supervisor delay. Exercise an actual lost worker and an offline cold restore before considering any rollout.

## Frozen interface · approved local development

Implement the host contract above. Only local isolated qualification. No publication, deployment on real infrastructure or actual business effects. Baseline commit 15f33387.

- maple.durable.graph_runtime exports Deployment, install_dispatch and serve with the signatures above. stop supports is_set() and wait(seconds). serve returns the number of successful transitions. Deployment.plan provides the existing submit/status/approve/sweep/resolve methods. Accept valid designer documents with policy tenant studio, bind to explicit workspace. Deployment.capability equals plan.cap. Reject untrusted input, expose no dynamic imports. Use existing database roles.
- tools._studio_graph_runtime.attach(source, db, deployments) binds a fixed-scope StudioData host to its own non-owner Database login and list of Deployment objects. No attachment by default or under project routing. Require workspace match, bind role to source. For identity-enabled Studio require matching access for writes. Key-only listener is limited to explicit loopback attachment. Existing independent approval remains outside HTTP.
- Snapshot graphRuntime:true when configured. POST /api/graph-runtime with exact body {op:"catalog"} returns {deployments:[{capability,implementation,inputs:{name:type},effects:[node],graph:{name,entry,nodes},positions:{...}}],canSubmit:boolean}. Graph is static topology only (fork,join,next,select,routes,writes), never policy values. {op:"submit",capability,runId,inputs} and {op:"status",capability,runId} both return {runId,capability,state,generation,next,completed:[node],events:[{seq,event,generation,recorded}],active:boolean}. next nullable. Redact credentials, approval IDs, state values, actors and handler data. Safe {error:string} for recoverable input/database errors, 403 for permission violations. State uses existing PostgreSQL names. Allowlist /graph-runtime.js and /graph-runtime.css in management_studio.py.
- Build → Graph Designer with graphRuntime flag mounts registered execution panel, including visual topology, progress refresh, explicit submit confirmation and recovery by ID. No synthetic graph commands in that panel. When disabled behavior unchanged. Preserve existing Studio theme. Browser fixture python -m tests.studio_graph_runtime_lab emits JSON line with author and reviewer arrays [url,key] like tests.studio_lab. Starts a separate worker, uses one registered capability invoice@r1 with integer amount input. Values under 10000 complete. Higher amounts await review. stdin line approve RUNID grants via separate login in this fixture only. Blank line or EOF ends lab.

### Least privilege refinement

The reviewer login receives a capability-scoped graph_observer grant through grant_observer(owner, principal, deployment). The optional installer supplies graph_progress for metadata-only reads. The Studio reviewer must never receive the database approver permission. Separate trusted clients issue actual approvals.
