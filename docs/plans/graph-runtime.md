# Implementation and qualification

1. Establish actual crash behavior with independent OS processes and PostgreSQL. Stop the test worker inside a handler and verify pure recovery versus effect reconciliation.
2. Freeze the runtime interface after approval. Bind exact graph, policy and implementation revisions. Discover queued work without listing unrelated workspaces. Provide supervised operation independent of open browser sessions.
3. Integrate registered plans and status into Studio with explicit configuration. Keep synthetic and durable commands independent.
4. Verify scoped access, approval races, restart, uncertainty, UI behavior and rollback on local disposable resources. No external release.

## Proposed host contract

Use maple.durable.graph_runtime.Deployment(document, workspace, version, implementation) where document is a detached Studio graph, policy, positions and effects. Rebind only the Studio tenant to the authenticated workspace at explicit registration. Fail on a foreign tenant. Validate graph and policy before any I/O. Bind the immutable implementation identifier to the PostgreSQL plan fingerprint. Only trusted operator code supplies a handler mapping. The browser never selects code or changes deployment configuration.

- Deployment exposes plan (GuardedPlan), capability, workspace, implementation, document (detached copy) and define(owner). A separate install_dispatch(owner) adds the optional polling routine after Database.install and before Database.grant. No modification to the sealed baseline migration.
- serve(db, deployment, agent, handlers, stop, *, lease=30, interval=0.5, max_steps=None) registers with a bounded TTL. It discovers eligible run IDs in PostgreSQL, performs individual fenced transitions until stopped or bounded and withdraws on clean exit. Multiple processes may serve the same capability. Never auto-approve or retry a handler outside the authority.
- Studio uses an explicitly attached fixed-scope catalog only. A persistent author may submit a selected pre-registered version and read its own run. Production reviewers remain read-only here. A separate authenticated PostgreSQL approver grants an exact request via the trusted host. Review grants and resolution are unavailable to the page. The lab can run without this catalog.
- Status projection excludes inputs, raw checkpoint values, intents, reviewer tokens, actor names, error details and credentials. Bind a retry to the same run ID. Use read-only progress updates while the page is open. The worker keeps running after disconnect. Distinguish active, waiting for independent review, expired work awaiting reconciliation, closed, failed and complete.

## Integration specification for review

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
