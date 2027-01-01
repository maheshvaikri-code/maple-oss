<img width="358" height="358" alt="maple358" src="https://github.com/user-attachments/assets/299615b3-7c74-4344-9aff-5346b8f62c24" />

<img width="358" height="358" alt="mapleagents-358" src="https://github.com/user-attachments/assets/e78a2d4f-837a-4f72-919a-366cbe4c3eb5" />

# MAPLE Changelog

**Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)**

## [Unreleased]

### Shared interface

- Applied Studio branding to Web, the extension, Network desks, team activity, Connect, Observe and Operations. Added checks for logo and palette consistency across standalone and embedded interfaces.

- The Studio graph lab reads run state and reviewer decision IDs from a single PostgreSQL snapshot.

- Web Fleet keeps newly rendered controls disabled until the selected run finishes refreshing, preventing lost clicks during branch review.

- Studio rejects unsupported hosts before creating private exercise or workflow storage.

### Graph Designer

- The standalone editor uses the same MAPLE wordmark, charcoal header and red-orange controls as Studio in both system themes.

- Closing version comparison with Escape or Close now removes both preview canvases and preserves the editable draft.

### Production runtime

- Added [release administration](docs/production-admin.md) through separate authenticated operator and approver listeners, scoped health alerts and recovery checks for the new database functions.
- Added [private rollout plans](docs/production-rollout.md) with per-workspace manifests, signed model quality and cost checks, synthetic triage checks and pilot completion gates.
- Added [worker credential rotation](docs/production-provider.md), optional daily spend reservations and temporary withdrawal after provider failures. Existing environment-based credentials remain supported.

- Include registered release decisions, pending proposals, pauses and admission definitions in [workspace recovery evidence](docs/restore-evidence.md#production-release-checks). Refresh production references on the trusted source before cutover.

- Connect Bot, Workspace, Web Network, Fleet, Agent Harness, Mailbox and A2A to registered releases through [private host integrations](docs/production-runtime.md). Add a triage worker, independent Network handoff confirmation, tab-safe citation review, a cold recovery regression and an opt-in local Qwen trial.

- Add [governed activation](docs/production-runtime.md) for registered graphs, version-specific worker checks, release history, independent approval, pause and rollback.
- Add managed Studio readiness and submission, event and interval commands, an OpenAI-compatible text worker and host bindings for Agents, Connect and Observe. Existing lab projects remain isolated.

### Studio Workflows

- Add [project workflows](docs/studio-workflows.md) with private version storage, reusable steps, independent deployment and rollback review, synthetic triggers and recorded replay. Preserve step mappings through renames and undo.

- Save unfinished workflow revisions during a session, download and reopen editable drafts, and test exact and insufficient budgets before review.

- [Build → Workflows](docs/studio-workflows.md) brings ordered drafts, templates, undo and redo, JSON import, cost traces and comparison together with the project submission queue. Reviewers can inspect and decide proposals in the same page with their separate key.
- Protect edits during refresh and allow navigation away from Graph Designer during its initial read.

### Graph Designer projects

- Opt in to [local graph recovery](docs/graph-restart.md) with `--recover-graphs` and a private graph home. Keep synthetic checkpoints and receipts across shutdown. Reauthorize the original release and review outstanding approvals again.
- Stop local registered graph workers between transitions when their launcher exits unexpectedly. See the [shutdown checks](docs/qa/graph-restart.md).
- Edit groups of nodes, compare saved graphs visually and step through nested synthetic calls with breakpoints.
- Bind offline project agents and typed state. Check outputs and route coverage before proposing a release.
- Recover drafts, share review notes and transfer approved development designs to staging. The [local project guide](docs/graph-advanced.md) explains storage and restart boundaries.
- Inspect release coverage and event timing in Quality. Reviewers can control worker admission, pause, resume, replace and roll back within the lab.

### Unified Studio graph delivery

- Propose a saved and simulated graph, approve or reject its pinned release, then submit and follow registered work from the same Studio project.
- Keep release decisions and individual workflow visits separate. The disposable development and staging exercise uses private PostgreSQL, a dedicated approval key and synthetic workers. See the [walkthrough](docs/studio-graph-delivery.md).

### Registered graph execution

- Register a reviewed Designer document and trusted handler revision through [maple.durable.graph_runtime](docs/registered-graphs.md). Independent workers discover eligible runs in PostgreSQL, renew registration and stop between transitions.
- Attach a fixed workspace to Studio to confirm typed requests, follow the route and reopen a receipt. A dedicated graph observer can inspect progress without checkpoint values or approval rights.
- Added qualification for worker contention, database restart, approval recovery, lost responses and uncertain effects. The installer is opt-in. Existing lab approvals remain separate.

### Durable recovery

- [Workspace restore evidence](docs/restore-evidence.md) now covers guarded graph definitions, checkpoints and audit records. Refresh trusted references before a planned cutover. Recovery checks exercise sudden worker loss before an effect acknowledgment and restore a pending approval from a verified cold copy.

### Build → Graph Designer

- [Execution threads](docs/graph-threads.md) add incremental progress, checkpoint recovery, independent branches and versioned project graph and agent calls in the disposable lab. Run comparison now locates the first differing checkpoint.

- [Design and compose graphs](docs/studio-graph.md) in the unified lab. Map typed inputs, validate guardrails, save immutable project versions and compare offline runs with checkpoint coverage. Reviewers retain read-only access. Workflow approvals remain separate.

### Studio projects

- [Choose organization, project and environment](docs/studio-projects.md) under the logo. Create, clone, archive and restore projects. Grant reviewer access, manage lab budgets and alias names, share templates and inspect recent changes.
- Connect a private persistent catalog to explicitly configured local PostgreSQL databases for read-only reporting. The unified lab isolates agent state and approvals per environment. Existing fixed-scope launchers and MAPLE Workspace remain available.

### Build → Agent Harness

- [Supervise synthetic procurement](docs/harness-workspace.md) in the unified lab. Save versioned evidence and constraints, run independent local workers, inspect tool receipts and evaluation checks, and pause, cancel, replay or branch runs. Reviewers can authorize a local archive lookup and decide report release separately.
- Reserve shared work before dispatch. Interrupted turns remain held and exact duplicate commands cannot repeat the work.

- [Run a team exercise](docs/agent-harness.md#management-studio), inspect the review checkpoint and reuse goals from up to eight recent receipts. Lost responses require refreshing before another run.

### Build → Agent Playground

- Aligned the Playground panels and kept the shared practice topic editable after each run. Authors can evaluate the last response directly and see how to recover when a citation is missing.

- [Compare managed agent versions](docs/studio-playground.md) using an isolated topic or a saved suite. Temporary model and tool changes, traces and eight recent experiments stay separate from release evidence.

### Build → Agents

- Added [versioned instructions, custom source text, limits, refusal rules and test cases](docs/studio-agent-builder.md). Authors can preview an unsaved definition and qualify the saved version with up to eight cases. Staging requires all configured cases to match.

- Added a [managed agent catalog](docs/studio-managed-agents.md) with immutable versions, clone and archive, local SDK bindings, test evidence and per-agent usage in the disposable lab. Authors can stage, request review, promote, stop, start, restart, scale and roll back local deployments. A separate reviewer session approves or rejects the exact version and requested release capacity.

- Added [draft editing, test evidence, evaluation, staging preview and rollback](docs/studio-build-agents.md) to the Agents page in the offline lab. Registration counts and assigned runs remain independent. Registry polling preserves draft edits.

### Studio navigation

- Moved workspace tools into the sidebar, removed the duplicate page bar and preserved pending page selections during updates. Added a [guide to 59 destinations](docs/studio-actions.md).
- Added reversible lab feature controls, worker capacity changes, manual scheduling and individual offline exercises for Bot, Workspace, Web and Web Network. Expanded health, queue, runtime, benchmark and policy inspection.
- Cleared stale connector evidence when a change starts, including when confirmation is lost.

- Added [ten workspace groups](docs/management-studio.md#navigate-by-task), 59 searchable destinations, keyboard shortcuts for page search and a mobile menu. Existing Studio shortcuts and administrator sign-in remain available.

### Studio ecosystem · Phases 127–150

- Added a [role-aware component directory](docs/studio-ecosystem.md) with standalone paths, Workbench navigation and offline controls for synthetic workspaces.
- Added an authenticated loopback API and CLI, shared revision checks, work limits, agent evaluation, reversible staging and run-history restore checks. Existing workflow and policy approvals remain separate.

### MAPLE Agents · Phases 113–126

- Added an [opt-in Python SDK](docs/agents.md) over MAPLE Autonomy with explicit provider routing, simulated models, tool schemas, middleware, typed responses, correction limits and tenant admission.
- Added prompt history and rollback, inline text, CSV and JSON ingestion, hybrid retrieval, citations, scoped memory, reusable pipelines and five team patterns.
- Added synthetic playground previews for authenticated Studio runners. Existing queued work still requires independent review.

### Web Network · Phases 93–112

- Added a [private Studio lab](apps/maple-web/NETWORK-LAB.md) with a visual workflow designer, offline browser checkpoints, explicit sync, scoped peer discovery, delegation and independent review.
- Added simulated partner trust and manual scheduling, a versioned synthetic Agent Harness team, an in-process MCP fixture behind Connect and content-free Observe evaluations.
- Unified the signed desk, private SDK, workflow converter and Studio on [one graph format](apps/maple-web/NETWORKS.md). Studio enforces step budgets across checkpoints. Extension permissions stay unchanged. [Qualification](docs/qa/web-network-lab.md) covers the local simulation.

### MAPLE Agent Harness · Phases 81–92

- Added an opt-in [Python supervisor and Studio profile](docs/agent-harness.md) for trusted synthetic agents. The existing `maple harness` test commands retain their behavior.
- Added bounded handoffs, skill and policy callbacks, preflight routing, token reservations, fixed local artifact checks and a private SQLite journal. Uncertain attempts stay blocked.
- Added independent review and server-side withholding of runner output until approval, including on replay and duplicate requests. Branches start with a separate budget and decision. See [local qualification](docs/qa/agent-harness.md).

### MAPLE Web · Phases 66–80

- Added the [Web Fleet lab](apps/maple-web/FLEET.md) with disposable tenant access, PostgreSQL checkpoints, independent human review, branching, offline Connect reads and functional evaluations.
- Added a Studio worker panel, audit history, revocation, Observe export and a same-origin client in the private Web SDK. Existing package versions and extension permissions stay unchanged.
- Added signed static desk upgrade and rollback, isolated browser qualification and a required three-engine check. See the [qualification record](docs/qa/web-enterprise.md) for pending evidence.

### Added

- [WorkflowTimeline](docs/workflow-time-travel.md) for trusted synthetic workflows. Inspect checkpoints, rerun successors, branch with reducers or a different model, resume approvals and compare outcomes. The PostgreSQL lab journal supports independent clients, inspection-only imports, holds, age-based archive, restore and audit.

### Documentation

- Reorganized the [MAPLE guide](README.md) around a local review and a Python request. Added an AG-UI sequence diagram, a guide to resume versus replay and direct paths to deployment, operations and recovery.

### Time Travel · Phases 58–65

- Added an opt-in [Python API and private Studio debugger](docs/time-travel.md) for a synthetic procurement workflow. Replay stored outputs, branch at eligible checkpoints and keep the original untouched.
- Added offline selection strategies, simulated model styles and Observe comparisons for supplier choice, price, delivery and token cost. Branches never inherit approval.
- Added local PostgreSQL qualification for worker loss, session restart, concurrent requests, bounded storage and tenant isolation.

### Workspace operations · Phases 51–57

- Added a [private incident exercise](docs/workspace-operations.md) with redacted stage history, Mermaid export and separately authenticated closure. Both gateways reject a closed submission ID. Original durable evidence remains available in the lab.
- Added local [routing and topic recall](docs/workspace-routes.md) and [matched answer evaluation](docs/workspace-quality.md). These tools use synthetic input and leave the browser SDK at 1.0.0.
- Added [bounded worker replicas and a matched trial](docs/workspace-scale.md) plus the [ecosystem capability audit](docs/capability-audit-51-57.md).

### Workspace runtime · Phase 50

- Added an opt-in [handbook worker lab](docs/workspace-runtime.md) with two local gateways, three PostgreSQL-backed worker processes, author recovery and revision-bound review.
- Added redacted progress streaming to the unpublished [browser SDK 1.0.0](docs/workspace-sdk.md). Simulated model trials cover usage and uncertain outcomes. A [local Qwen 1.7B trial](docs/qa/workspace50.md#local-qwen-trial) verified follow-ups, replay and Studio token totals.
- Restored the charcoal, off-white and red-orange palette in Enterprise and Runtime. The theme toggle survives reloads in the same tab. Stage names stay readable at 200% zoom.

- Added [Enterprise Workspace](docs/workspace-enterprise.md) and the [browser SDK 1.0.0 contract](docs/workspace-sdk.md). The opt-in lab supports pinned local OIDC, searchable history, an approval inbox, reversible archives, specialist handoffs, plain text retrieval, approved loopback MCP inventory and separate Studio budget controls. The SDK is served from the gateway. No registry release.
- Fixed lost-response recovery, stale edits and attachment retention in the enterprise workflow. Gateways reject inconsistent identity assignments. Earlier Workspace launch modes remain available.

- Added the optional [Workspace team lab](docs/workspace-team.md). Two local gateways share PostgreSQL conversations and exact-revision decisions. Workspace preserves unsent edits during synchronization, uses a read-only Connect handbook and optionally calls a pinned local Qwen model. Studio shows tenant-specific audit events, latency, token coverage and estimated costs.

- [Workspace](docs/workspace.md) now supports up to eight linked questions per thread, optional local storage for restartable reviews, a fixed handbook tool stream, AG-UI state snapshots and session counts from MAPLE Observe. The original text endpoint remains available.

- Added [MAPLE Workspace](docs/workspace.md), a private local preview for drafting cited support replies, reviewing exact revisions and checking a synthetic receipt after an interrupted response. It streams assistant text through a limited AG-UI adapter. By default, server state expires when the launcher stops. Sign out to clear displayed data.

- Reorganized the [MAPLE README](README.md) around the [ecosystem](README.md#maple-ecosystem) and [architecture](README.md#architecture). The guide now separates [enterprise controls](README.md#enterprise-engineering) from [release status and planned work](README.md#roadmap-and-releases).

- Expanded the [main README](README.md#how-to-read-this-guide) into a hands-on guide to building, reviewing and recovering a support workflow. Added a [component catalog](README.md#features-and-capabilities), [Studio profiles](README.md#choose-a-studio-profile) and [deployment procedures](README.md#deployment-guide).

- Reorganized the [main guide](README.md) around a two-agent example, deployment choices and Studio review. Moved detailed examples to the [runtime guide](docs/runtime-guide.md) and refreshed the application, demo, launch and n8n guides.

- Added [Phase 45 enterprise qualification](docs/enterprise-30-45.md#repeatability-gate) to Durable runtime CI. Three fresh Python processes compare synthetic outcomes and publish aggregate timings. The existing acceptance runner now validates fixture values from the first iteration.

- Fixed a Studio race that could silently ignore draft actions after Operations or during a manual policy refresh, including Retry. Cached workspace controls wait for the policy snapshot.

- Added a [supervised Studio rehearsal](docs/studio-pilot.md) with decision filters, role guidance and browser verification of withdrawal, rejection, approval and recovery after a lost response.

- Fixed the lab gateway handoff when a busy response crosses the polling deadline. The database still authorizes every acquisition.

- Added a [workflow benchmark matrix](docs/workflow-benchmarks.md) for invoice latency, throughput, CPU and peak memory, plus a separate local MAPLE and Temporal worker recovery comparison.

- Added [offline build evidence](docs/evidence-verification.md) with detached signature verification, runtime file comparisons and a disposable signing trial before CI installs the wheel.

- Added [Core and Web workflow migration](docs/workflow-interop.md) for bounded stateless chains and fork/join groups, with execution checks in both runtimes.

- Added a [persistent retrieval trial](docs/retrieval-lifecycle.md) with a private SQLite corpus, permission checks before lexical ranking, terminal expiry and deletion, and recovery verification.

- Added [offline Connect qualification](docs/connect-qualification.md) with per-handler workers, strict receipts and a network-disabled Docker check against the installed wheel.

- Added [Observe AI controls](docs/observe-ai-controls.md) for shared local spending limits, restart-safe usage settlement and per-case checks of signed release evidence.

- Added [operational checks](docs/enterprise-verification.md) for independent Studio directory clients, PostgreSQL cold restore, concurrent workflows and a restricted local Kubernetes Job.

- Added [local enterprise qualification](docs/enterprise-30-45.md) and optional private decision receipts to the synthetic Studio review lab. Restart never restores approval authority.

- Management Studio uses labeled green, yellow, blue and red states in both themes and distinguishes directional changes from informational metrics. Routes enforces the runtime limit of eight parallel branches without discarding a larger conditional draft.

- [Studio 29](docs/studio-29.md) adds read-only incident guidance, linked task and agent evidence, historical Observe trends and host-declared extension ownership, permissions and approved releases. The separate disposable submissions lab supports withdrawal, rejection and one-shot synthetic execution after independent approval.

- [Studio 28](docs/studio-governance.md) adds exact run timelines, extension selection checks, distributed manager and credential status, conditional and parallel workflow drafts and versioned proposals. Only the disposable author lab allows synthetic connector changes. Fixed an idle-claim race in the two-worker lab fixture.

- Added [Studio 27](docs/studio-evidence.md) with two-window Observe comparison, optional read-only Connect installation state, visual workflow authoring and a disposable two-worker evaluation campaign. Workbench keeps keyboard focus when switching tools and reveals the selected control on narrow screens.

- Added the [Management Studio Workbench](docs/studio-workbench.md) with workspace history, approval and reconciliation queues, revision events, agent and workflow evaluation metrics, Connect contract search, graph validation, Harness tests, deterministic evaluations, Web report preview, optional Bot sample, mailbox checks and recovery manifest comparison. Workflow approval requires an opt-in disposable lab and a separate credential.

- Studio now displays the MAPLE knot and lowercase wordmark on the charcoal sign-in header and navigation rail in both themes.

### Studio capability search

- Added [enterprise coverage and priorities](docs/studio-capabilities.md), a session-aware capability finder, agent and run filters, and navigation from registrations to assigned runs.
- Applied the charcoal, off-white and red-orange website palette to Studio. The sign-in and workspace toggles share a page-local theme choice.

- Deferred the website concept and stopped tracking the last file under `website/`. Local files stay in place.

### Supervised multi-site recovery

- Completed a [three-host PostgreSQL 18 handoff](docs/qa/studio-multisite.md#final-three-host-handoff) with a disposable VM writer, a separate recovery host and a Mac witness. The synthetic trial reconciled three workflows and 12 resident jobs.

- Added the [Phase 24 drill](docs/studio-multisite.md) with a single-use promotion record, replicated pool checks, independent gateway processes and a second handoff after a cold rebuild.
- Added regression tests for interrupted approvals, stale settlements, replay divergence and changed gateway code. The drill uses disposable data and leaves the public runtime unchanged.

### Resident pool recovery

- Added [gateway and PostgreSQL recovery drills](docs/studio-recovery.md) for repeatable resident jobs, including combined loss, state comparison and refusal of late results.
- Added isolated fixed workers, source archive verification and an expanded [feature guide](README.md#features-and-capabilities) covering enterprise phases 1–23.

### Cross-platform fixes

- Enforced the HTTP request deadline during partial body reads, including when socket shutdown leaves a Windows reader waiting.
- Fixed SCIM listings without query parameters on Python 3.10.
- Refused private Studio credentials and resident pipes before accessing unsupported operating system facilities.

### Resident agent pools

- Added [resident MAPLE workers](docs/studio-lifecycle.md), durable batch submission, bounded replacement, controller takeover and stale result rejection for private synthetic jobs.
- Added two-person pause, resume, credential rotation and revocation in Studio with retained administrative history.
- Fixed retry placement so a third compatible worker can receive work after two failures.

### Distributed scheduling

- Added [shared PostgreSQL reservations](docs/studio-scheduler.md), stale launch fencing and a synchronous replication drill for disposable databases.
- Added MAPLE agent dispatch, optional pinned SSH worker channels, and managed pause and resume decisions in Studio. Existing SQLite mode remains available.

### Runtime orchestration

- Added a private [synthetic pool controller](docs/studio-orchestration.md) with host and tenant limits, skill matching, drain, bounded retry and durable leadership fencing.
- Added isolated task processes and independent result checks. Existing Studio permissions and durable worker contracts remain unchanged.

### Distributed Studio operations

- Added [background collection and ingestion](docs/studio-distributed.md) through dedicated reporting roles and bounded aggregate streams. Managed Studio can consume those observations without resampling.
- Added private HTTPS webhook and chat formats with durable delivery claims, retry limits and quarantine. Separate managed accounts request and approve a retry cycle.
- Added consistent journal snapshots and witnessed restore to fresh storage. Recovery invalidates reminder authority and requires separate delivery reconciliation.
- Recorded a monitored synthetic three-host client trial, independent reviews and offline replay. No external provider delivery or database promotion was performed.

### Studio Control Center

- Compare up to eight reporting clusters with per-cluster thresholds, 24 hours of observed minutes, coverage, SLO and SLA comparisons, signed error budgets and hourly usage snapshots.
- Retain incident transitions and local notification history across Studio restarts. Download a bounded JSON snapshot for local integration.
- Request, approve or reject temporary warning reminder pauses through separate managed accounts. Critical transitions bypass pauses.
- Added an opt-in [Control Center](docs/studio-control.md) and a second disposable PostgreSQL runtime in the native lab. Existing launch commands remain available.

### Studio Operations

- Added an authenticated Operations view for leases, workflow health, tenant policy counts, source outages and process-local incident escalation and recovery.
- Added optional workspace-dedicated Observe traces, usage, latency, cost and ledger capacity estimates. Partial retention windows are labeled and cannot clear an earlier error incident on missing evidence.
- Extended the native Studio lab with synthetic cross-producer traces and Playwright checks. See the [operator guide](docs/studio-operations.md).

### Added — Native Studio identity

- Store one tenant per dedicated PostgreSQL database. Register and revoke named administrators, issue temporary containment access and require independent approval for grants.
- Export verifiable audit records, rotate the directory key and clear access during isolated recovery. Exercise the [five-profile lab and failover drill](docs/studio-resilience.md) with synthetic data.

### Added — Shared Studio identity

- Coordinate operator access and revocation through a bounded, authenticated PostgreSQL directory. Require a second administrator to confirm grants and access changes.
- Discover supported SCIM capabilities and test managed OIDC, retention and witnessed recovery in the [synthetic lab](docs/studio-hardening.md).

### Added — Studio identity administration

- Manage organizations, teams, users and configurable access levels in a separate MFA administrator console. Suspend users, revoke operator sessions and review the latest 200 security events.
- Opt in to a shared private SQLite directory on a trusted POSIX host. Link existing Studio profiles by immutable member ID. PostgreSQL still enforces policy approval.
- Provision users and groups through a scoped local HTTPS SCIM subset. Retirement preserves history. Use [the three-profile lab](docs/studio-directory.md) with disposable synthetic identities only.

### Added — Management Studio identity

- Choose local password and authenticator sign-in or single sign-on through a pinned OIDC provider that asserts MFA. Studio keeps the development key mode as the default.
- Bind one identity to the operator, tenant, workspace and role. Enterprise sessions expire after 15 minutes idle or eight hours total. A new login or logout invalidates the old session.
- Try the [disposable two-role lab](docs/studio-identity.md) with `python -m tests.studio_lab --local`. The browser gate also exercises a local HTTPS identity fixture.

### Added — Enterprise Management Studio

- Inspect agent registrations, workflow stages and aggregate decisions for a configured tenant and workspace. Download redacted node totals.
- Draft grants and rules, offboard an identity, compare changes and use separate operator sessions to approve or reject a proposal. Values beyond browser integer precision require the operator CLI.
- Run a disposable PostgreSQL lab from the [Studio guide](docs/management-studio.md). Existing Python APIs, storage schemas and extension privileges are unchanged.
- Update light and dark layouts for Web, the Bot widget, network views, popup, Designer, Connect, Operations and Observe. Add a pinned [design workflow](DESIGN.md) and repeatable Playwright checks.

### Added — Enterprise governance operations

- [Operator console](docs/governance-ops.md) for JSON policy comparison, immutable proposals, separate database authors and reviewers, grant removal and baseline monitoring.
- A disposable PostgreSQL recovery drill verifies policy and decision continuity. CI now requires the operator workflow, drift and recovery scenarios.

### Added — Distributed governance qualification

- [Internal control plane](docs/control-plane.md) checks policy versions against a dedicated tenant writer, aggregates node decisions and supports offline simulation. Federation maps explicitly trusted certificate-bound identities into local reviewer accounts.
- The governance and durable CI jobs now require named distributed control scenarios.

### Added — Enterprise governance

- [ManagedPolicy](docs/governance.md) combines host-controlled roles, purpose, clearance and expiry with existing enterprise identity and human approval checks.
- A tenant-bound SQLite journal gates admission on durable evidence. Operators can expire records and report aggregate decisions. Runtime quality CI checks named governance scenarios.

### Added — Disaster recovery qualification

- A [six-scenario rehearsal](docs/recovery-assurance.md) now checks receipt loss and recovery time through verified application results. Durable CI requires the aggregate and named negative tests.
- Offline restore checks both file trees, an independent workspace pin and external receipts. Failover verifies completed and queued work on both replacement nodes.
- A rolling worker rehearsal probes service across two real revision handoffs. The guarded database upgrade and previous-client rollback remain separate checks.

### Added — Enterprise capacity

- Boundary accepts an optional shared TenantCapacity for weighted concurrent work. Durable run_pool accepts connection_limit to reuse PostgreSQL sessions within one pool. Existing defaults are unchanged. See [capacity guidance](docs/capacity.md).
- CI checks filtered queue polling, tenant isolation, database cleanup and two-process workflow bursts.

### Fixed — Queue admission

- Cancellation and direct assignment release pending capacity. Selective polling preserves retry order and caches bounded type misses. New eligible work invalidates cached misses and wakes consumers.

### Changed — Core runtime resilience

- RunServer caps concurrent request workers at 32 and enforces a ten-second input deadline. Overload can close a connection without a response. See [shutdown and recovery guidance](docs/resilience.md).
- FaultTolerantExecutor now uses one bounded timer worker per executor and cancels pending timers on stop. Retry delays respect the configured maximum after jitter and scaling.
- CircuitBreaker isolates concurrent recovery probes. The retry helper rejects invalid budgets and delays and stops on explicit retry prohibitions and uncertain outcomes.

### Changed — Database integrity

- SQLite StateStore upgrades dedicated files to format 2. Stop older writers first. Conditional creation accepts zero. Positive expected versions now reject missing keys. Writes and deletes check versions under the database lock.
- Core SQLite initializers reject incompatible schemas. Durable PostgreSQL records ordered installation history and verifies critical keys and ownership. See the [upgrade guide](docs/persistence.md).
- The disposable identity drill recognizes an exact PostgreSQL refusal masked by pg8000 cleanup while continuing to reject connectivity failures.

### Added — Supply chain checks

- Scan committed Git objects and built Core archives for known credential formats. Generate a CycloneDX inventory for the Python qualification and Web locks.
- Require complete Web and Python advisory evidence and credential lifecycle tests in the security workflow. Only the lock inventory is uploaded. See [operator guidance](docs/supply-chain.md).

### Changed — HTTP request validation

- RunServer, Designer and both MAPLE Web gateways share strict JSON and header validation. EnterpriseRunServer checks required fields and wire types on 29 POST routes before admission.
- Added a five-surface CI check. Clients should send one JSON object, omit unsupported encodings and remove unknown enterprise command fields. See [request contracts](docs/request-contracts.md).

### Added — Enterprise identity for RunServer

- Added a loopback HTTPS listener with mandatory client certificates, pinned issuer keys, certificate-bound OAuth access tokens, live revocation checks and per-route permissions.
- Bound HITL operations to independent reviewers and required audit acknowledgement. Added a CI evidence check for the identity tests. Existing development listeners retain their configuration.

### Added — Engineering checks and documentation

- Added application CI for installed Bot, Web and Designer. Durable CI now rehearses upgrades and rollback. Both jobs check required pytest evidence including human approval decisions.
- Linked ten translated installation guides from the README and documented human-in-the-loop (HITL) review for local and distributed workflows.

### Added — Enterprise operations and reliability

- [Private operations layer](docs/enterprise-operations.md) adds opt-in admission and correlation on three HTTP hosts, weighted SQLite and PostgreSQL budgets, bounded JSON logs, Prometheus counters, optional OpenTelemetry spans, Observe projection, readiness and draining, and offline SLO checks with searchable incident reports. Existing hosts retain their defaults.

### Added — Guarded workflow qualification

- [Phase 8](docs/graph-qualification.md) adds a disposable PostgreSQL upgrade and client rollback rehearsal, a two-process approval race, narrow keyboard regressions and operator stop conditions. The existing runtime and public interfaces are unchanged.

### Added — MAPLE Graph Designer

- [Phase 7](docs/graph-designer.md) adds a loopback browser editor, stage policy controls, immutable SQLite versions, comparison, synthetic Harness replay and read-only inspection. Run `python -m maple.designer` to try the bundled invoice graph. No live tools are invoked.

### Added — Guardrail integrations

- [Phase 6](docs/guardrail-integrations.md) adds offline Harness route coverage and fault injection, Observe decision and cost correlation, and guarded Connect operations for agent tools and workflow nodes. Existing callers opt in explicitly.

### Added — Guarded distributed execution

- [Phase 5](docs/distributed-guardrails.md) adds private PostgreSQL plan pins, leased graph steps, single-use review across processes, plan retirement and manual reconciliation for uncertain effects. Install the additive schema and issue scoped grants before use. Existing local and static execution paths remain available.

### Added — Local guardrails and graph workflows

- [Local execution](docs/local-guardrails.md) adds opt-in agent enforcement, typed versioned graphs, workflow transition checks and single-use review before sequential nodes. The static distributed compiler rejects guarded plans.

- [Stage policies](docs/guardrails-foundation.md) evaluate versioned, bounded rules against proposed state. Existing configurations keep their previous behavior.

### Added — MAPLE Connect

- [Phase 9](docs/connect-phase9.md) adds regional routing and drains, gated database promotion and reconciliation, pinned federated tokens, operator, viewer and auditor console roles, centralized audit history, estimated connector costs and a private catalog SDK. Existing connector contracts remain unchanged.

- [Phase 8](docs/connect-phase8.md) adds an opt-in distributed manager, SQLite and PostgreSQL control stores, cross-worker revocation, shared rate and circuit limits, expiring admissions, an uncached Vault KV v2 resolver and a private HTML dashboard. Existing manager and Gateway APIs are unchanged.

- [Phase 7](docs/connect-phase7.md) adds opt-in connector management, revision-checked access, credential rotation and OAuth refresh through host callbacks, per-binding rate and concurrency limits, circuit recovery, passive health, compatibility reporting, a searchable inventory and local Observe events.

- [Phase 6](docs/connect-phase6.md) adds 50 read-only workplace operations with `workplace_reader`, `workplace_inventory`, an offline CLI and a repeatable loopback HTTPS trial.

- [Phase 5](docs/connect-phase5.md) adds 50 business metadata readers, the business inventory command and the Python functions `business_reader` and `business_inventory`. Each operation requires a grant and approval.

- [Phase 4](docs/connect-phase4.md) adds 50 data, storage and cloud metadata readers. Search with `python -m maple.connect data`. The host selects allowed resources and provides credentials or dedicated database connections.

- [Phase 3](docs/connect-phase3.md) adds 25 metadata readers for engineering teams. List the profiles offline, grant individual operations and expose only operator-selected resources. Provider behavior was exercised with synthetic fixtures.

- [Phase 2](docs/connect-phase2.md) adds five email, five workplace chat and five notification connectors alongside WhatsApp and Telegram. Search the offline inventory with `python -m maple.connect messaging`. Provider requests are tested with synthetic fixtures only.

- Add [WhatsApp Business and Telegram Bot text operations](docs/connect.md#whatsapp-and-telegram) with exact destination lists and per-request approval. Verified with offline HTTP doubles only.

- [Create and search a private connector catalog](docs/connect.md) with three read-only snapshot connectors and a loopback MCP client.
- Bind approved operations to Core tools with exact grants, explicit credential aliases and a versioned local SQLite audit journal. Includes a synthetic CLI workspace and failure-path tests.

### Added — private HTTPS browser qualification

- [Run the policy desk](apps/maple-web/NETWORKS.md#private-https-policy-desk) on three loopback origins with signed peer receipts, two separate approvals, one read-only MCP session and optional local Qwen streaming.
- Validate schema-driven forms, HTTPS channels and bounded event streams with the Web SDK. Qualify a signed site copy in Chrome and report its manifest digest. Earlier signed static sites remain verifiable.

### Added — browser networks and static deployment preview

- [Build and verify a signed agent website](apps/maple-web/NETWORKS.md) with a local CLI and a synthetic support desk. Export a content-free Observe trace after a run.
- Run bounded conditional workflows in the browser SDK. Register trusted specialists, use host-provided chat and read-only MCP transports, verify consented peer receipts and render text-only review cards.
- The extension’s existing permissions are unchanged. Partner and MCP integrations use fixtures in qualification. The optional local Qwen test uses a host bridge.

### Changed — project guides and verification

- [Start with a local request and reply](README.md#quick-start), then choose between [live routing](README.md#running-distributed-agents-from-this-checkout), [recoverable work](README.md#durable-workflows) and [replicated telemetry](README.md#observe-and-evaluation). Architecture and sequence diagrams cover the nine project READMEs and the [detailed n8n guide](n8n-integration/docs/README-DETAILED.md).
- Added implementation maps to [Bot](apps/maple-bot/README.md), [Web](apps/maple-web/README.md) and [examples](examples/README.md). Clarified which [adapter demos](demo/README.md), [interactive demos](demo_package/README.md), [launch checks](LAUNCH/README.md), [n8n workflows](n8n-integration/README.md) and site assets can run from this checkout.
- Recorded the [three-host Observe trial](docs/qa/observe-resilience.md). One collector continued accepting telemetry during a listener outage. Repair and duplicate replay left both ledgers with the same 18 synthetic events and zero pending rows.

### Added — Observe resilience preview

- Persist signed events and track independent collector confirmations across outages and restarts.
- Exchange introspected identities for short viewer or responder grants. Preview and explicitly send signed incident updates. See the [operator guide](apps/maple-web/RESILIENCE.md).

### Added — Observe distributed operations preview

- [Stream signed telemetry](apps/maple-web/OPERATIONS.md) to paired local collectors with producer, viewer and responder permissions. Capture measured Qwen usage and route reliability, quality and billing alerts to persistent internal queues.

### Added — MAPLE Observe Enterprise preview

- [Collect signed browser and Core batches](apps/maple-web/ENTERPRISE.md) in persistent per-tenant ledgers. The read-only local console compares agent, evaluation, workflow and model metrics across adjacent windows, highlights regressions and distinguishes missing usage or pricing.

### Added — MAPLE Web Observe

- [Inspect recent browser runs](apps/maple-web/README.md#inspect-browser-runs-with-maple-observe), review agent and workflow checks, compare median and P95 latency, and download a redacted history. Completed comparisons share trace IDs with the existing Core export.

### Added — MAPLE Web local comparison controls

- The [Chromium extension](apps/maple-web/README.md#change-the-limits-once) can preview and apply a one-time budget and delivery change on the offline demo. It verifies the new comparison and shows a redacted receipt. The read-only offer list remains available with the same permissions.

### Added — MAPLE Web inference

- The private v0.2.0-dev.0 browser SDK runs bounded linear scoring with WebGPU and WebAssembly. The [offline workflow desk](apps/maple-web/PLATFORM.md#browser-native-inference) demonstrates synthetic support-ticket classification with a manual review option.
- The [three-host trial](docs/qa/web-site-trial.md) exercised durable Web jobs after Chrome exited, with receipts verified after reopening.

### Added — MAPLE Web platform

- Build a private [Web SDK](apps/maple-web/PLATFORM.md) with typed module workers and a local numeric workflow.
- Pair a dedicated gateway with scoped Core identities, submitter and reader rights, an offline IndexedDB queue and recoverable receipts for comparison and numeric jobs.

### Added — MAPLE Web connected pilot

- Embed the local MAPLE Bot guide or [pair the gateway](apps/maple-web/CONNECTED.md)
  with Python Bot, optional local Qwen inference and a separate Core worker.
  A saved receipt recovers the result after the browser closes.
- Review the offline demo's structured offers with the unpacked Chromium
  extension. Reading requires a toolbar grant and a button press.

### Added — MAPLE Web local browser pilot

- [Compare offers](apps/maple-web/README.md) using three local browser workers,
  optional input checkpoints and a manual Observe export. This advisory demo
  cannot place orders or control other sites.

### Added — MAPLE Observe development preview

- [Observe](docs/observe.md) adds private tenant ledgers, signed batch exchange,
  opt-in agent and Bot metrics, eval and workflow checks, versioned token
  pricing, regression gates, trace inspection and offline HTML, Prometheus
  and JSON reports. Ledger commands require local POSIX storage.

### Added — local MAPLE Bot preview

- Search selected text and Markdown files with the separate
  [MAPLE Bot CLI](apps/maple-bot/README.md). Try a demo, ask one question
  or explore matching passages interactively with source line citations.

### Licensing

- Adopted Apache-2.0 for MAPLE and its n8n integration. Removed repeated
  license boilerplate and retained creator credits. Enterprise support is
  optional. Earlier distributions retain their original terms.

### Enterprise Hardening

- Added private controls for fenced lab promotion, fleet credential
  rotation, conditional keyed effects, audit custody and resumable streams.
  Rehearsed compatible worker rollback. The [qualification report](docs/qa/enterprise-controls.md)
  records the independent review, regression and hosted Linux results.

- Added opt-in trusted Agent discovery and routing, bounded static
  workflow stages, pending-mail quotas and restart-safe evaluation
  scheduling. Workers check the installed plan before claiming work.
  See the [three-host results](docs/qa/distributed-work.md) and
  [private release limits](docs/releases/distributed-work.md).


- Added [recovery drills](docs/qa/recovery-boundaries.md) for disk-backed
  PostgreSQL crashes, lost replies around commit and automatic lab
  promotion with synchronous replica reconstruction. Recorded three-host
  partition and isolated guest power-loss results.

- Recorded [three-host qualification](docs/qa/three-host-pools.md) for
  concurrent Linux workers, replacement and verified recovery of three
  queued tasks after a controlled lab promotion.

- [Run persistent agent pools](docs/agent-pools.md) with bounded
  concurrency, lease renewal during work, registration renewal during
  idle periods and cooperative drain. No schema or CLI change.

- [Check a two-host workflow and message](docs/two-host.md) with distinct
  logins, reply verification and duplicate suppression. Site preflight
  accepts matching PostgreSQL 18 tools alongside 17. The three-host
  recovery gate still requires distinct machines.

- [Rehearse three-host recovery](docs/site-qualification.md) with an offline
  build and host check, separate workflow processes and verified audit
  archives. The Harness now checks temporary storage and socket path
  length before creating its local recovery lab.

- [Check client receipts, current grant policy and audit archives](docs/enterprise-reconciliation.md)
  during recovery. Added active session revocation, credential replacement
  and fenced PostgreSQL promotion drills. Holds block archive eligibility.

- [Compare a restored workspace](docs/restore-evidence.md) against an
  independently pinned reference before restarting workers. The optional
  command reports changed categories across nine PostgreSQL ledgers,
  including changed grants and replies with unchanged row counts.

- [Resume a conversation, retrieve a reply and recover a checkpoint](docs/state-continuity.md)
  across process restarts. Optional PostgreSQL modules add shared context,
  durable request keys and operator-configured successor rules. Existing
  Agent calls retain their original behavior.

- Secure NATS rejects unpaired Unicode surrogates before publish and
  delivery. Added coverage for workspace revocation and recovery without
  a notification. See [what MAPLE remembers](docs/state-durability.md).

### Distributed development preview

- [Secure NATS](docs/secure-nats.md) authenticates configured direct links
  and checks separation policy on send and receipt. Existing Agent transport
  defaults are unchanged. Guarded artifact digests now reject trailing newlines.
- [Shared memory and handoff](docs/coordination.md) provide versioned
  writes and checkpoint transfers for authorized PostgreSQL logins.
- [Recovery checks](docs/durable-readiness.md) report promotion blockers
  and potential retention candidates without changing the database.
- [Remote tracing and evaluation](docs/distributed-monitoring.md) connect
  spans across processes and reconcile sequenced pass/fail reports.

### Added — MAPLE mailbox protocol preview

- [Use the optional mailbox profile](docs/mailbox.md) for structured agent
  addresses, direct trusted peers, task results and delivery receipts.
  The kit includes JSON schemas, conformance fixtures and an AgentInbox
  revision 3 adapter. Existing MAPLE contracts remain unchanged.

### Added — MAPLE Harness preview

- [Run and evaluate trusted tools](docs/harness.md) with explicit permissions,
  approval checks, call and cost limits, and a cooperative deadline.
- Use `maple harness test` offline. The optional `drill` command checks
  worker loss after a ticket update. Use `inspect` to read an authorized
  receipt without fetching its payload or result.

### Fixed — replication acknowledgement and broker recovery

- An interrupted synchronous replication wait now reports COMMIT_UNCONFIRMED.
  Identical replays wait for fresh confirmation without repeating workflow
  events. [Upgrade the schema and every writer](docs/durable-runtime.md#upgrade-the-pilot-before-submitting).
- NATS drains on reconnect, prevents concurrent publication of the same queue
  head and isolates invalid envelopes. Heartbeats retry transient failures.
  Explicit shutdown stops reconnect attempts. Pending agent subscriptions
  must be restored before queued messages drain on a fresh connection.

### Added — worker telemetry and recovery checks

- Collect per-worker claim latency, lease loss, stale ownership refusals and
  recovery start timing through MetricsRegistry. Added replication commit
  loss, populated upgrade and NATS restart drills. The local qualification
  suite now measures saturation, worker isolation and ticket recovery
  alongside Temporal. The reference load now fails on missed latency targets
  and rejects retry-distorted start times. See the [evidence](docs/qa/durable-qualification.md).

### Added — recovery verification

- The durable CI job now promotes an isolated PostgreSQL 17 standby after
  primary shutdown and verifies recovery of completed, leased and queued
  work. A second drill cuts one worker's database access during an external
  action and checks stale writes and duplicate prevention after reconnect.

### Added — optional distributed workflow runtime

- Discover live workers by workspace and workflow version. PostgreSQL verifies
  permissions on each operation. TCP connections require verified TLS.
- Submit by stable key, inspect progress, approve, revoke, cancel and recover
  by receipt. Pure and keyed actions have bounded retries. Uncertain opaque
  effects pause for review. See the [operator guide](docs/durable-runtime.md).
- Added synthetic ticket, load, lease recovery, TLS and restore drills, plus
  a PostgreSQL CI job. The durable extra requires Python 3.11 or later.
  Legacy stores and live transport contracts are unchanged.

### Added — distributed agent requests over NATS

- A running agent can request a reply from a worker in a separate process or
  host using the existing Message format. See the [two-terminal example](examples/distributed_agents.py).
- Discovery and response waiting share a timeout. Stopping an agent wakes
  pending distributed requests. Duplicate active correlation IDs are rejected.
- Agent startup reports connection and subscription errors before registering
  the agent. Intentional NATS shutdown no longer warns about reconnecting.
- Regression tests cover bounded pre-connect queueing and ordered live delivery.

### Fixed — NATS agent construction

- Refusing unsupported security controls no longer leaves a background
  thread running. Missing drivers still report `BROKER_DEPENDENCY_MISSING`.
- Mixed-case NATS schemes preserve the configured server instead of falling
  back to localhost. NATS connection logs, cluster diagnostics, registry
  metadata and displayed construction errors omit URL userinfo.

### Fixed — `Agent.send()` over NATS reported failures as successes (ADR-170)

`NATSBrokerSync.send()` returned `Result`, but `Agent.send()` does
`message_id = self.broker.send(message); return Result.ok(message_id)`.

Over NATS that produced **`Result.ok(Result.ok("id"))`** — `unwrap()` gave a
`Result`, not a message id. And when the transport failed, `Result.err(...)`
was wrapped as **`Result.ok(...)`**: a failed send reported as a success. The
fail-open class this series exists to close, undetected in the one transport
nobody could execute.

`send()` now returns `str` and raises, matching the in-memory broker and what
`Agent` already expected. **Breaking for direct callers** of that transport.

### Added — backpressure over NATS (ADR-170)

The last delivery capability. Core NATS publish hands the message to the client
and returns, so there is nothing to be full; MAPLE now holds a **bounded
outbound queue** and drains it.

- `QUEUE_FULL` once `max_queue_size` is reached, `MESSAGE_TOO_LARGE` above
  `max_message_bytes` — refusing rather than growing, as ADR-159 settled for
  the in-memory broker.
- Admission order is fixed: **size, then policy, then presence, then
  capacity**. Too-large is refused whatever the depth; a message nobody can
  receive is dead-lettered rather than taking a slot.
- The queue answers something else the suite asks: `send()` **before
  `connect()`** is now accepted and drained on connect, instead of failing.
- A message that cannot be published stays at the head, so a hiccup costs
  latency rather than data.

**The bound is MAPLE's, not the transport's.** A full queue means this client
is producing faster than it can hand off; it says nothing about the server.
JetStream would make "outstanding" real through acknowledgement and is the
better long-term answer, but it requires server features and provisioned
streams — not a library's decision to impose.

**NATS now runs the conformance suite itself.** Not a weaker parallel suite:
the same tests, parameterised over a live NATS factory selected under the
`nats` marker, which the CI job runs against a real server. It stays out of the
default `BROKER_FACTORIES`, which must remain constructible without
infrastructure.

What is still absent is **security enforcement**, and it is *refused* rather
than faked (ADR-157).

### Fixed — `receive()` no longer races the handler loop (ADR-169)

`Agent.receive()` and the background handler loop read the **same** queue, so
on a started agent whichever polled first won and a caller got messages only
sometimes.

It was found while writing the ADR-165 tests: the loop ate the message and the
test failed with `No handler found for message type HI`. The workaround then
was to not start the agent — the race was documented in a test and left in the
code.

- A waiting `receive()` now takes precedence; the handler loop defers while any
  receiver is blocked, and resumes the moment the last one returns.
- **Deferring before the `get()` is not enough.** The loop may already be
  blocked inside `get()` when a receiver arrives, and would consume the very
  message it is waiting for — measured, the receiver timed out at 5s. So after
  a successful `get()` the loop re-checks and **hands the message back**.
- Refusing was implemented first and reverted: it removes a legitimate pattern
  and makes ADR-165's parked-receiver wake unreachable. It broke six tests for
  exactly that reason.

Costs, stated: a receiver parked indefinitely holds handlers off (that is what
pulling means, and ADR-165 ends the wait on shutdown), and a handed-back
message goes to the back of the queue, so ordering around that narrow window
can change.

### Investigated — the flaky loopback tests are not understood yet

A group of autonomy tests that start a real HTTP server fail intermittently on
Windows under load with `ConnectionAbortedError [WinError 10053]`. Three
hypotheses were tested and **all three were wrong**:

- **A Windows `SO_REUSEADDR` port hijack.** Real and measured — on Windows a
  second socket *can* bind a port already being listened on. But fixing it with
  `SO_EXCLUSIVEADDRUSE` did not help, and the comparison that suggested it had
  was confounded.
- **Shutdown aborting in-flight responses.** Measured false: `server_close()`
  returns without waiting, and the handler still completes and the client still
  gets its response.
- **Ephemeral port exhaustion.** Measured false: it failed with 94 sockets in
  `TIME_WAIT` and passed with 319.

No change was kept, because none was shown to help. The failure reproduces on
code byte-identical to `main`, at roughly one or two per 88 tests. Recorded
here so the next attempt starts from what has already been ruled out rather
than repeating it.

### Fixed — version claims that shipped wrong in 2.2.0's PyPI description

`README.md` is the PyPI `long_description`, and **a PyPI description is
immutable once uploaded**. Two lines written during release preparation were
true when written and false the moment 2.2.0 was published, on 2.2.0's own
page:

```text
| **2.2.0** | Prepared. ... the suite is green; **not yet published**. |
Until 2.2.0 is published, `pip install maple-oss` gives you 2.1.0 and none of this.
```

No content was missing — the 2.2.0 feature sections, `FileBroker`, and the
ADR-162–168 summaries all shipped correctly. What shipped wrong was a
*status* claim about the release being released.

This is the same defect the 2.1.0 → 2.2.0 work removed ("Not yet published"
sitting on a published package), reintroduced one release later in the file
that becomes the artifact.

**The version badge was worse.** It read `version-2.1.0` on 2.2.0's PyPI
page — the first thing anyone sees. The version carriers were bumped and the
badge, which is a version claim like any other, was not.

- All three lines corrected: the badge, the release-status row, and the
  "until 2.2.0 is published" sentence.
- Three guards in `tests/test_release_workflows.py`: the README must not
  describe the current `VERSION` as prepared or unpublished, must not contain
  "Until `<version>` is published", and **the version badge must match the
  `VERSION` file**. Each was verified by reintroducing the exact text that
  shipped and watching it fail.

**2.2.0's PyPI page cannot be corrected** — a description is immutable once
uploaded, and cutting a release only to fix documentation was not worth it.
These corrections and their guards ship with the next version instead; the
published 2.2.0 page keeps the wrong badge permanently.

## [2.2.0] - 2026-09-05

### Added — metrics leave the process (ADR-162)

Thirteen modules implement `get_statistics()` and none of it left the process:
no Prometheus endpoint, no OpenTelemetry, no statsd. 2.1.0 sharpened this by
adding `refused`, the earliest honest signal that producers are outrunning
consumers — and the number an operator most needs to alert on.

- `maple.monitoring.metrics` renders any `get_statistics()`-style callable in
  the Prometheus text exposition format, using **only the standard library**.
  No runtime dependency is added, per `standards/dependency-policy.md`.
- `MetricsRegistry` takes callables rather than snapshots, so collection stays
  correct as state changes. `collect()` returns plain `Sample` objects with no
  MAPLE types in them, so forwarding to OpenTelemetry, statsd or JSON is a
  short function rather than an integration.
- `render_prometheus()` returns a **string**. MAPLE binds no port and starts no
  server: serving is deployment, which the operational boundary assigns to the
  host — the same line that keeps TLS and credentials outside the library.
- Counter/gauge types are **declared, not inferred**. A counter mislabelled as
  a gauge breaks `rate()` silently, so unknown keys default to gauge, which is
  the safe direction. A test asserts every key the broker emits is declared, so
  an omission surfaces in CI rather than in a dashboard.
- Names are normalised (`maxQueueSize` → `maple_broker_max_queue_size`), and
  non-numeric statistics such as `queue_type` and `supported_methods` are
  skipped rather than coerced. Booleans export as `1`/`0`.
- A source that raises is skipped so metrics can never be the reason a process
  fails — and the failure is **counted** as `maple_metrics_source_errors` and
  logged, because a subsystem whose metrics silently vanish is indistinguishable
  from one that was never registered.
- Duplicate series are collapsed to the first. Prometheus rejects an entire
  scrape containing the same series twice, so two registrations of one subsystem
  with no distinguishing labels would have taken down every metric rather than
  the ambiguous one. Collisions are warned about once and counted in
  `maple_metrics_duplicate_series`.

Both health counters export zeros for healthy registries — a counter that
appears only after its first failure cannot be alerted on before it. A registry
with nothing registered still renders nothing.

Values are rendered without loss. The obvious `%g` formatting was rejected
during implementation: at six significant digits it exports 1048576 as
`1.04858e+06`, which reads back as 1048580.

96 tests; the module is at 100% statement coverage.

### Added — presence over NATS (ADR-168)

Two of the three capabilities NATS lacked are now real, built on one mechanism:
subscribers announce themselves on `maple.presence.<agent_id>`, and every
connected broker keeps a local cache of who was last heard from.

- **`is_routable` answers for the cluster**, not just for one client's own
  subscriptions — so `Agent.send(require_routable=True)` is meaningful over
  NATS, and `supports_routability_check` is `True`.
- **Undeliverable messages are counted and dead-lettered.** A receiver nobody
  serves is *not* published into a subject with no listener; it is reported,
  which is the same meaning "undeliverable" has on the in-memory broker.
  `reports_undeliverable` is `True`.
- A beacon is published **on subscribe**, not just on the heartbeat, so an
  agent is visible as soon as it exists. The TTL is several heartbeats wide,
  because a single lost beacon evicting a live agent would cost a message.
- An agent a broker serves itself needs no beacon — no liveness window for the
  single-process case.

Presence rides the transport it describes: if NATS is reachable, so is
presence. No second piece of infrastructure to fail separately.

**The cost, stated plainly:** during the liveness window a real subscriber can
look absent, and a message sent in that gap is refused rather than published.
A partitioned broker will refuse messages for agents alive on the other side —
the correct failure for a partition, but a change from "publish and hope".

**Backpressure is still absent, and that is two decisions rather than work.**
Core NATS publish holds no queue to be full, so MAPLE would need its own
outbound queue or JetStream; and the conformance suite expects `send()` to
*raise* where this transport returns a `Result`, so behavioural conformance
needs a breaking change to its public API. NATS therefore stays out of
`BROKER_FACTORIES`.

Also: `NATSBrokerSync` duplicated the capability declaration and was updated in
one place only — the "fixed one instance of a duplicated thing" mistake the
2.1.0 retrospective named. It now derives it from `NATSBroker`, with a test
asserting they are the same object.

### Fixed — two more NATS defects the live server exposed

With the connection fixed, the behavioural tests ran for the first time and
found two more. Neither was visible by reading the code.

**`broker_url` was ignored entirely.** `NATSConfig.servers` defaulted to
`localhost:4222` and nothing read `config.broker_url`, so
`Agent(Config(broker_url="nats://prod-cluster:4222"))` connected to **localhost**
and reported success. This is the defect class ADR-157 exists to close —
configuration accepted and discarded — in the one transport nobody could
execute.

It surfaced sideways: a test pointing at a dead port reported a successful
connection. It had never been pointing at the dead port. `broker_url` now
reaches the client, and an explicitly supplied `NATSConfig` still wins.

**No message was ever delivered.** `NATSBrokerSync` drove its event loop with
`run_until_complete`, which runs the loop only for the duration of one call. A
subscription registered by `subscribe()` had nothing dispatching its callbacks
afterwards. Measured against a live server: the publish succeeded and the
subscriber never heard it.

The wrapper now owns a private event loop on a background thread and submits
work with `run_coroutine_threadsafe`, so the loop keeps running between calls.
Handlers run on that thread. `disconnect()` stops it and joins.

### Fixed — the NATS transport could never connect

The first CI run against a live server found it immediately:

```text
Failed to connect to NATS: Client.connect() got an unexpected keyword
argument 'max_payload'
```

`connect()` passed `max_payload` to `nats-py`'s `Client.connect()`, which does
not accept it — in NATS that value is advertised by the **server** and read
from the client. Every connection attempt raised `TypeError`, so **this
transport had never worked**, with any version of the driver.

Nothing caught it because its code was inspected rather than executed. ADR-161
described the gap as five missing members; the transport could not open a
connection.

- The kwarg is removed.
- `NATSConfig.max_payload` is now used for something real: after connecting,
  MAPLE compares it with the limit the server advertises and warns when the
  configuration promises more than the server will accept.
- Two regression tests. One checks **every** kwarg `connect()` passes against
  `Client.connect`'s actual signature, catching the whole class cheaply. The
  other pins `max_payload` specifically, because it reads plausibly enough to
  be added back — and it runs without the driver installed.

### Added — CI measures the NATS transport against a real server

NATS was the only part of MAPLE whose behaviour was **described rather than
measured**. It needs `nats-py` and a live server, neither of which exists on a
developer machine by default, so every claim about it came from reading the
code — which is how ADR-161's five "missing members" turned out to understate a
gap that is really capability-shaped.

- A `nats` CI job runs a `nats:2.10-alpine` service container, installs
  `.[nats,dev]`, waits for the port, and runs `tests/integration/test_nats_live.py`
  against it.
- **It is a required gate.** A job nothing gates on is decoration, so `CI
  Summary` now fails if the NATS job does not succeed.
- **A skipped run fails the job.** "No server reached" and "everything passed"
  look identical otherwise, so the step parses the JUnit XML and exits non-zero
  if anything skipped. Verified by feeding it both shapes.
- The suite is marked `nats` and **deselected by default**, so local runs stay
  hermetic and skip cleanly without the driver.

Ten tests, in two halves. What the transport *does* — a message crossing the
broker, statistics counting what was published, unsubscribe stopping delivery,
a refused connection returning a typed error. And what it *does not*: **no
backpressure, no MAPLE-side size admission, no undeliverable reporting, no
remote routability**, each asserted as currently false so the day one changes,
this file fails and the change is deliberate.

Those are the measurements the conformance work has to be designed against.

### Changed — the NATS transport now satisfies the contract structurally

ADR-161 pinned five members the NATS transport lacked — `get_statistics`,
`is_routable`, `set_separation_policy`, `set_undeliverable_handler`,
`unsubscribe`. They exist now, and `describe_conformance(NATSBrokerSync)`
reports `conforms: True` with nothing missing.

**It is still not conformant.** What remains is not a matter of adding methods:
NATS publish is fire-and-forget, so **backpressure, undeliverable reporting and
routability are capabilities the transport does not natively provide**. The
capability flags stay `False` and it stays out of `BROKER_FACTORIES`, because
everything in that dict has to pass the behavioural tests — and passing is the
only thing that counts as conforming.

Two of the new members refuse rather than pretend:

- **`set_separation_policy` raises.** Accepting a separation-of-duties policy
  this transport cannot enforce is the exact pattern ADR-157 forbids: a
  security control taken and then ignored, leaving a caller believing a
  boundary exists.
- **`set_undeliverable_handler` warns.** The hook is stored so the member
  exists, and a warning says it will never be called — a hook that silently
  never fires is the defect ADR-159 and ADR-162 exist to close.

`is_routable` answers from local subscriptions only, because a NATS client
cannot see who is subscribed elsewhere on the cluster.

**A regression that came with the improvement, and was closed.**
`Agent.send(require_routable=True)` gated on `hasattr(broker, "is_routable")`.
Gaining the method would therefore have turned every remote NATS agent into a
false `UNROUTABLE` refusal. The check now consults
`CAPABILITIES.supports_routability_check`, so a transport that declares it
cannot answer is not allowed to veto the send.

Packaging: a `nats` extra is declared (`pip install maple-oss[nats]`), which
ADR-161 recorded as missing.

**Not verifiable here.** `nats-py` is not installed and there is no NATS server
in this environment, so the local-bookkeeping members are tested against an
instance built without the import, and nothing touching the network is claimed
to work. Behavioural conformance needs CI with a real server.

### Added — FileBroker: multi-process on one host (ADR-167)

**MAPLE is no longer a single-process runtime.** `FileBroker` is the second
implementation of the `Broker` contract, which is what turns ADR-161's protocol
from a description of one class into a contract.

```python
Agent(Config(agent_id="w", broker_url="file:///var/run/maple/spool"))
```

It passes the conformance suite **unchanged** — 43 passed, 1 skipped — and
delivers across real process boundaries. The test that matters: **3 consumer
processes, 60 messages, each delivered exactly once, 0 duplicates.**

**Exclusion is by lock, not by rename.** Claim-by-`os.rename` is the obvious
primitive and it was measured misbehaving across processes on a supported
platform:

```text
races: 200
exactly one winner : 8
BOTH won           : 192
```

Both racers were told they had won, 96% of the time, so a transport built on it
would deliver most messages twice. The behaviour is unexplained, and unexplained
is disqualifying for an exclusion primitive. The spool instead uses MAPLE's
existing `_InterProcessFileLock` (`msvcrt.locking` / `fcntl.flock`), which
already backs `FileTaskQueue` and measured 4 processes × 150 increments with
zero lost updates.

- One file per message, fsynced and moved into place, so a partial write cannot
  corrupt another message and the pending count is a directory listing.
- **Presence and topic files are per *instance*.** Several processes may serve
  one agent, so a shared path means concurrent writers — and on Windows
  `os.replace` onto a destination another process holds open fails with
  `PermissionError`. A local run passed and CI on Python 3.9 / Windows did not;
  publish de-duplicates so an agent served twice still receives one copy.
- **Presence files make "undeliverable" decidable across processes.** An empty
  inbox cannot distinguish *nobody is listening* from *nobody has looked yet*. A
  subscriber refreshes a presence file; a receiver with none is dead-lettered
  and counted. A crashed process's presence expires by age, so a crash degrades
  to undeliverable rather than to an inbox nobody drains.
- **Latency is a poll interval, not a signal.** ADR-166's condition variable
  does not cross processes. On one host the in-memory broker remains the right
  choice; this one trades latency for reach, and the capability flags say which
  is which.
- `durable=False` is declared deliberately: messages are files and outlive a
  process, but there is no replication, no ordering across agents, and no
  exactly-once claim — a capability flag is a promise.
- `ENFORCES_SECURITY_POLICY = False`, so ADR-157 refuses it a
  security-configured agent rather than accepting controls it would ignore.
- `file://` is added to `Config.KNOWN_SCHEMES` and the broker dispatch together,
  which the ADR-164 drift test requires.

**Still outstanding: NATS to conformance.** That is what makes MAPLE
multi-*host* rather than multi-process.

### Changed — delivery starts on a signal, not a tick (ADR-166)

The last Tier 3 item, and the roadmap named the wrong cost. It described the
broker's `time.sleep(0.01)` loop as a wakeup problem — *"wakes 100 times a
second whether or not anything is moving"*. Measured, idling is nearly free:

```text
1 idle broker : 0.0 ms CPU over 3.0s  (below the measurement floor)
10 idle scopes: 31.2 ms CPU over 3.0s (1.04% of a core)
```

What the poll actually cost was **latency on every hop**: a message waits on
average half a poll to be noticed.

| | p50 | p95 | max |
| --- | ---: | ---: | ---: |
| 10 ms poll | 4.8 ms | 10.0 ms | 16.6 ms |
| **signalled** | **0.33 ms** | **0.62 ms** | **0.85 ms** |

Paid per hop, so a five-step agent chain spent ~25 ms in sleep alone.

- The delivery loop now waits on a `threading.Condition` that every enqueue
  path signals — `send()`, the fallback queue, and `publish()`.
- The condition has **its own lock**, not the broker's: the drain holds
  `self._lock` while copying queues, and mixing them would tie waiting
  semantics to the drain's locking.
- A pending flag carries a signal across the gap between the drain and the
  next `wait()`. `Condition.notify()` wakes current waiters only, so without
  it a message enqueued in that window would be signalled to nobody.
- A 500 ms fallback wait remains as insurance against a future enqueue path
  that forgets to signal — such a path then costs latency rather than
  stalling. Fifty times less often than the poll it replaces.
- `disconnect()` signals too. Without that a 500 ms wait would make shutdown
  *slower* than the 10 ms poll, undoing ADR-163 and ADR-165.

Idle CPU falls below the measurement floor as a side effect rather than as the
point.

### Fixed — waits end when the thing they wait for does (ADR-165)

The last Tier 2 item. Four sites waited without a timeout; three were real
defects and the count itself was wrong.

**`Agent.receive()` never woke.** A thread parked with no timeout stayed parked
forever:

```text
receiver parked      : True
stop() took          : 0.13s
receiver still parked: True   (after stop + 2s)
outcome              : never returned
```

`stop()` returned cleanly and left the thread wedged — no error, no exception,
no way to learn the agent was gone. It now wakes in ~0.05s with
`Result.err(AGENT_STOPPED)`.

**`Stream.receive()` had the same defect on `close()`.** `close()` set a flag,
messaged subscribers and unregistered the handler, but never touched the buffer
a local reader was blocked on. It now wakes with `STREAM_CLOSED`.

**An unbounded join on an LLM stream collector** hung the calling thread for as
long as a provider stalled. It is now bounded by `LLMConfig.timeout` — the
tolerance the caller already declared — plus a grace margin, so the provider's
own timeout fires first and MAPLE's join is a backstop for one that does not
honour it. Expiry returns `LLM_STREAM_TIMEOUT`.

**`TaskQueue` was never a defect.** Its unbounded `_condition.wait()` is woken
by `stop()` calling `notify_all()`; a parked caller returns in 0.00s. It
matched a text search for a wait with no timeout argument. Left alone, with a
test so nobody converts a correct condition variable into a polling loop later.

Timeouts were **not** added to these waits. A caller passing no timeout is
asking to wait until the message arrives, and turning that into "wait N seconds
then fail" would break a legitimate pattern to paper over a different bug. An
indefinite wait stays indefinite while its subject is alive; it now ends when
its subject does. Shutdown is signalled with an `Event` rather than a sentinel
value, because a sentinel needs one per parked waiter and a miscount leaves
someone wedged.

Only shutdown changes behaviour: the event is set by `stop()` and `close()`,
never at construction, so an agent that has not started yet blocks exactly as
before.

### Fixed — configuration is validated at construction (ADR-164)

`Config` had no `__post_init__` and no `validate()`. Nine invalid
configurations were all accepted, each surfacing later as something else:

- `agent_id=""` or `None` produced an agent that started fine, whose every
  `send()` returned **`Ok`** and delivered **nothing**.
- `max_queue_size=-5` made every send fail **`QUEUE_FULL`** — an operator
  hunting a slow consumer that does not exist.
- `max_queue_size=0` delivered anyway; the bound meant nothing.

**A typo defeated ADR-157.** That ADR made a transport which cannot honour
`SecurityConfig` refuse at construction, so a `nats://` deployment can never
silently run in-process. The dispatch matched with
`broker_url.startswith("nats://")`, so:

```text
nats://host:4222     -> refused (working as designed)
nats:/host:4222      -> in-process, silently   (one slash)
NATS://host          -> in-process, silently   (wrong case)
natss://host         -> in-process, silently   (typo)
redis://host         -> in-process, silently   (unsupported transport)
```

Deploy with `NATS://prod-cluster` and every message stays local while the
deployment reports healthy — the exact failure ADR-157 exists to prevent,
reachable by holding shift.

- `Config.__post_init__` now validates and raises `ConfigurationError` (a
  `ValueError` carrying MAPLE's usual `.error` dict). `Config.validate()` is
  public for callers assembling configuration dynamically.
- `agent_id` must be a non-empty string; `broker_url` must be a non-empty
  string with a recognised scheme; the performance bounds must be integers
  ≥ 1 — checked as integers, so `1.5` is refused rather than truncated later.
- Broker scheme matching is **case-insensitive** in both validation and
  `_create_broker`, per RFC 3986.
- A URL naming a transport MAPLE knows must be spelled `scheme://`;
  `nats:/host` is refused with the correct form rather than falling back.
- **Scheme-less values still work.** `localhost:8080` appears in 8 places
  including `examples/helloworld.py`, and nobody types that believing they
  configured a cluster. Refusing it would break the flagship example to
  prevent a mistake with no failure mode.
- A test pins `Config.KNOWN_SCHEMES` against the schemes `_create_broker`
  actually dispatches on, so a new transport cannot be added to one and not
  the other.

### Fixed — two clocks, and a drain phase on shutdown (ADR-163)

Two Tier 2 roadmap items, both measured before being designed. The
measurements corrected the description of each.

**Durations no longer ride the wall clock.** `time.time()` steps under NTP.
With a 30-second circuit-breaker window, a **+1h step skipped the window
entirely** — handing out the very call it was blocking — and a **-1h step held
the circuit open for 3599.8 seconds** against a configured 1 second, a figure
the breaker reported itself.

- Reset windows, message TTLs, the queue dequeue deadline, link expiry, routing
  staleness and the agent receive deadline now measure with
  `time.perf_counter()`.
- **This is not a blanket replacement.** JWT `iat`/`exp` are RFC 7519
  NumericDate — epoch seconds verified by other parties — and audit entries
  record when something happened in the world. Those stay on the wall clock.
  Where a field is both a record and an input to arithmetic
  (`last_failure_time`, `Link.established_at`, queue `timestamp`), the
  observable field is unchanged and a monotonic companion was added, so
  ADR-162's exported metrics keep meaning what they say.
- `perf_counter` rather than `monotonic`: both are unadjustable, but
  `monotonic` resolves to **15.6 ms on Windows** — measured advancing over a
  10 ms sleep only 13 times in 20 — against `perf_counter`'s 100 ns.
- `CircuitBreaker.reset_window_elapsed()` is new, because
  `fault_tolerance`'s executor loop was re-deriving the window from
  `last_failure_time + reset_timeout` on the wall clock and would have kept the
  bug alive one layer up.
- `tests/test_clock_discipline.py` fails CI on a new wall-clock duration in the
  timing modules, and equally on a blanket replacement in the record modules.

**`stop()` drains instead of discarding.** Measured: of 40 messages sent to an
agent with a 250 ms handler, `stop()` discarded **38** with no error, no
counter and no log, returning in 0.11 s — every one accepted with an `Ok`
result that promised nothing.

- `stop(drain_timeout=None)` processes accepted work until it drains or the
  deadline passes, then closes intake. The drain waits on **both** the agent's
  queue and whatever the broker still holds for it: the delivery loop polls, so
  a message accepted moments before `stop()` is upstream, not local. Draining
  only the local queue reported a clean shutdown while 25 accepted messages
  were stranded. An idle agent returns immediately.
- It returns the number of messages it could **not** drain, also recorded on
  `agent.messages_undrained` and logged at WARNING. Losing work on shutdown can
  be an acceptable trade; losing it silently is not.
- `stop(drain_timeout=0)` is the previous behaviour, chosen explicitly.

**Stopping one agent no longer breaks its peers.** Brokers are shared across a
scope (ADR-160) while `disconnect()` stops that scope's delivery thread, so
`agent.stop()` tore down delivery for every other agent on the same bus.
Measured on the unmodified tree, a peer received a message after an unrelated
stop in **1 run out of 3** — flaky rather than absent, which is why it went
unnoticed. `stop()` now unsubscribes itself and disconnects only when no
subscriber remains. The same probe now passes 3 in 3.

**The unused per-agent thread pool is removed.** Every `Agent` constructed
`ThreadPoolExecutor(max_workers=10)` and shut it down without ever submitting
to it. The roadmap cited it as "~11 threads per agent"; measured at 1, 5 and 10
agents, the real figure is **2.0 per agent, flat**, because pool workers spawn
lazily. The claim was overstated 5.5× and is corrected in `docs/roadmap.md`.

### Breaking changes

- **`stop()` can now take longer**, bounded by `drain_timeout` (default 5s) and
  instant on an idle agent. `stop(drain_timeout=0)` restores the old timing.
- **`stop()` returns `int`** rather than `None`. Callers ignoring the return
  are unaffected.
- **`Agent.executor` no longer exists.** Nothing in the tree referenced it.

## [2.1.0] - 2026-09-02

### Fixed — broker refuses instead of buffering or dropping (ADR-159)

Measured against a stalled consumer: 25,000 sends were all accepted, 10,000 held
in the "bounded" queue and 15,000 in an unbounded list. The bound was decorative.

- **Backpressure.** A full queue now raises `BrokerOverflowError`, surfaced as
  `Result.err({"errorType": "QUEUE_FULL"})` with the limit in `details`. The
  unbounded spill path is removed; there is no longer any path that buffers
  without a limit.
- **Undeliverable messages are observable.** A message reaching zero handlers
  was previously discarded with no error, counter or log. It is now counted in
  `broker.get_statistics()`, logged once per receiver (rate-limited), and
  available through a new `set_undeliverable_handler()` dead-letter hook.
- **The delivery path is race-free.** `subscribe()` wrote the handler tables
  under the lock while `_deliver_message()` read them on the delivery thread
  without it. Handlers are now snapshotted under the lock and invoked outside
  it — closing the race without letting one slow handler stall every
  `subscribe()`.
- **Message size is bounded.** `send()` refuses a payload over
  `max_message_bytes` (default 1 MiB, matching `core/serialization.py`) with a
  distinct `MESSAGE_TOO_LARGE` error type.
- `PerformanceConfig` gains `max_queue_size` and `max_message_bytes`. Both are
  process-wide, because the in-memory broker is a process-wide singleton.

### Fixed — a transport that cannot enforce security now refuses (ADR-161)

- `Agent(Config(broker_url="nats://...", security=...))` constructed
  successfully while the NATS transport enforced **none** of `SecurityConfig` —
  no link policy, no separation of duties, no authorization. Construction now
  raises `BrokerUnavailableError` with `BROKER_CANNOT_ENFORCE_SECURITY` rather
  than accepting controls it will ignore. Brokers declare
  `ENFORCES_SECURITY_POLICY`; a transport that declares nothing is treated as
  non-enforcing.

### Changed

- `VERSION` and `__version__` to 2.1.0; README version badge updated.
- `make format` runs `black maple/` and `isort maple/` — the same tools and
  paths CI checks. The Makefile previously had no formatting target.

### Documentation

- Corrected the README's release status. It stated "PyPI publication remains
  pending; no PyPI upload has been performed"; `maple_oss-2.0.0` was in fact
  uploaded to PyPI on 2026-08-31.

### Added — scope isolation and the broker contract (ADR-160, ADR-161)

**AgentScope (ADR-160).** `broker_url` carries a namespace that was discarded:
every URL returned the same process-wide broker, so `memory://tenant-a` and
`memory://tenant-b` shared one bus, one set of handlers, and one discovery
registry. Agents on deliberately separate buses enumerated each other.

- `MessageBroker` instances are now keyed by scope, derived from `broker_url`.
  An absent or empty URL resolves to the default scope, so callers that never
  set one keep the single shared bus they have always had.
- The five class-level state dicts move onto the instance. The singleton was
  enforced twice — by `__new__` and by state living on the class — so removing
  only the first would have changed nothing.
- `AgentRegistry` belongs to the scope. This closes a cross-tenant discovery
  leak: `tenant-a` previously saw `['tenant-a-worker', 'tenant-b-worker']`.
- `MessageBroker.reset_scopes()` replaces the manual surgery test modules
  performed — resetting `_instance` and clearing five class dicts by hand,
  across 9 files.

Ten characterization tests were written and verified green *before* the
migration, pinning default-scope behaviour, and pass unchanged after it.

**Broker contract (ADR-161).** The two shipped brokers shared no interface and
had drifted six methods apart, two of them security and observability controls.

- `maple/broker/contract.py` defines a `Broker` `Protocol` and a
  `BrokerCapabilities` declaration, with delivery semantics stated per method
  rather than implied.
- A parameterised conformance suite holds every transport to the same
  observable behaviour. `MessageBroker` passes all 23 tests.
- The NATS transport is pinned as non-conformant by a test naming exactly the
  five members it lacks, so the gap cannot be forgotten and closing it is a
  deliberate edit.

### Note on versioning

2.1.0 carries behavior-breaking fixes. They are corrections to controls that
silently did nothing, not new restrictions, but code relying on the previous
behavior will observe changes — see the Breaking changes sections below.

### Changed — module boundaries, public surface, and CI (ADR-158)

- **No module-level import cycles remain.** `broker/broker.py` and
  `broker/nats_broker.py` imported `Config` at runtime but used it only in
  annotations; both now import it under `TYPE_CHECKING`. `autonomy/execution.py`
  moved to `core/execution.py` so `task_management/worker.py` no longer imports
  upward into `autonomy` — `maple.autonomy.execution` remains a re-export shim,
  so every existing import path still works.
- **`maple/monitoring/` is wired into the public API.** It shipped in the wheel
  while being unreachable from any other module and absent from `__all__`, and
  its `HealthMonitor`/`HealthMetrics` names collided with `maple.discovery`'s
  unrelated classes. Renamed to `ComponentHealthMonitor` /
  `ComponentHealthMetrics`, exported from the package root; the old names remain
  as aliases.
- **`Result.unwrap()` and `unwrap_err()` raise `UnwrapError`** instead of a bare
  `Exception`, so a caller contract violation is distinguishable from a domain
  failure. It subclasses `Exception` (existing `except Exception` is unaffected)
  and carries the wrapped value on `.value`.
- **One CI workflow is the gate, and it can fail.** The `CI Summary` job ran
  `if: always()` and only echoed job results, so branch protection requiring it
  would pass over a red build; it now fails explicitly. `test.yml` and
  `quality.yml` duplicated `ci.yml`'s triggers and matrix — their unique checks
  (black, isort, license headers, README sections) moved into `ci.yml` and the
  two workflows were removed.
- **flake8 no longer suppresses `F401`, `F811`, `F841`** in CI. They detect real
  defects and the tree is clean without them.
- The two inline `python -c` CI checks are now
  `tools/check_license_headers.py` and `tools/check_readme_sections.py`, which
  can be linted, typechecked, and run locally.

### Fixed — doctrine tooling

- `tools/doctrine_lint.py` no longer compares the Engineering Doctrine's
  version against a consumer repo's product version. Its version carriers are
  split by ownership: doctrine-owned files (`doctrine_mcp.py`, the plugin
  manifest) are checked wherever they exist, while product-owned files
  (`CHANGELOG.md`, `pyproject.toml`, the README badge) are checked only in the
  doctrine's own repository. The check had been dormant here purely because
  MAPLE's changelog headings did not match Keep a Changelog format; fixing the
  headings surfaced it as a false `v0.6.12 != 2.0.0` desync.

### Fixed — repository and test hygiene

- `example/` merged into `examples/`; `example/helloworld.py` is now
  `examples/helloworld.py`.
- Removed four one-off formatting scripts from the repository root
  (`fix_formatting.py`, `format_all_files.py`, `formatting_status.py`,
  `commit_formatting_fixes.py`). Two wrapped `black`/`isort`, one printed a
  cheat sheet, and `format_all_files.py` was a regex-based partial
  reimplementation of black that would produce diffs the real formatter
  rejects. `ci.yml` runs `black --check` and `isort --check-only` directly.
- Raised the loopback request timeout in `tests/autonomy/test_server.py` from 2
  to 30 seconds. Two seconds flaked under full-suite load with coverage
  tracing; the value only bounds a hang.
- Removed unsubstantiated "32/32 test validation" claims from `core/message.py`,
  `core/result.py`, and `core/types.py` docstrings.
- Corrected the test count in the README (1,912 → 1,936).
- Normalized `CHANGELOG.md` version headings to Keep a Changelog's `[version]`
  form. Recorded dates are preserved verbatim; no day precision was invented.

### Added

- `tests/core/test_result.py` — the `Result[T, E]` contract had no dedicated
  test module despite being the type every fallible API returns. Coverage of
  `core/result.py` goes from 68% to 100%.
- Contract tests in `tests/test_ci_workflows.py` covering the summary-job gate,
  the absorbed quality checks, and the un-suppressed lint rules.

### Fixed — broker configuration fidelity (ADR-157)

Three defects that shared one root cause: `MessageBroker` is a process-wide
singleton that froze its configuration at first construction, and `import
maple` performed that first construction itself.

- `import maple` no longer constructs an `Agent`. `validate_installation()`
  ran automatically under `if __debug__:` — true in every ordinary
  interpreter — and built an agent with a throwaway `memory://test` config,
  pinning the broker singleton before any user code ran. Every agent's
  `broker_url` was silently discarded from then on. The function remains
  public and callable, and is now free of side effects.
- A `SecurityConfig` supplied by any agent after the first now reaches the
  broker. `security_config`, `link_manager`, and `_auth_manager` were frozen
  at first construction, so — because of the defect above — every user
  security configuration was dropped. Adoption follows the existing
  separation-policy rule: only ever add or replace with a non-`None` value,
  never clear.
- `require_links` now fails closed. The enforcement block was nested inside
  `if self.link_manager:`, so a broker without a link manager skipped the
  check entirely and the send proceeded. It now raises `SecurityError`.
- `SecurityError` is defined once. It existed as two unrelated classes in
  `maple.broker.broker` and `maple.error.types`, so catching one missed the
  other. Both import paths now name the same class, and it is exported from
  the package root along with the new `BrokerUnavailableError`.

### Breaking changes

- Agents constructed with **different** `broker_url` values now get different
  brokers and cannot message each other. Previously every URL shared one bus.
  No existing test relied on cross-URL messaging — verified before the change —
  but external code that did will observe the difference.
- `MessageBroker._agent_queues` and the other four state dicts are instance
  attributes. Code reading them off the class breaks; use the broker instance
  or `get_statistics()`.
- `MessageBroker._instance` no longer exists. Use `reset_scopes()`.

- `Agent(Config(broker_url="nats://..."))` without `nats-py` installed now
  raises `BrokerUnavailableError` instead of silently returning an agent
  backed by the in-memory broker. Same for `s2://` without `streamstore`.
  The previous behavior made a misconfigured deployment look healthy while
  every send stayed in-process. The exception carries the underlying typed
  error on its `.error` attribute.
- `send()` on an agent configured with `require_links=True` now raises
  `SecurityError` when no link manager is available, where it previously
  succeeded.
- Because security configuration now reaches the broker, `AuthorizationManager`
  is live for security-configured agents. It checks both sender and receiver,
  so a secure agent cannot send to a peer that has never subscribed. Agents
  subscribe on `start()`; this affects callers that send before starting the
  receiver.
- `validate_installation()` no longer constructs an `Agent`, so it validates
  imports and core types only. Its return shape is unchanged.

### CI and release workflow

- Restored an explicitly authorized manual PyPI publication target while
  keeping Test PyPI available for pre-release validation.
- Added a direct reusable-workflow handoff from tag releases to PyPI so
  publication does not depend on a release event emitted by `GITHUB_TOKEN`.

## [2.0.0] - 2026-08-29

### CI and release hardening

- Promoted the MAPLE package metadata and public documentation to `2.0.0`.
- Switched the PEP 621 license declaration to a setuptools-compatible
  `LICENSE` file reference so Python 3.8 editable installs pass metadata
  validation.
- Fixed the remaining Python 3.8 runtime boundaries in the durable outbox
  test annotations and Doctrine state intent indexing.
- Restored Python 3.8 runtime compatibility and added Python 3.8 coverage to
  the release test matrix.
- Removed the shared JWT signing-key fallback; JWT operations now fail closed
  unless the host supplies an explicit secret with at least 32 UTF-8 bytes.
- Added revoked-token enforcement to JWT authentication and removed raw token
  prefixes from revocation logs.
- Validated release-tag shape and passed release tags to GitHub CLI through
  quoted environment variables.
- Resolved all strict CI line-length findings and added the existing MAPLE
  author notice to every `maple/**/*.py` module without weakening the checks.
- Reformatted Protocol stubs and bounded source literals so the exact CI
  Flake8 command passes without blanket suppressions.
- Stabilized formatter-sensitive multiline strings, closed the cross-platform
  Windows lease typing boundary, and made missing optional protobuf discovery
  fail closed without raising during serializer initialization.
- Declared the HTTP A2A adapter's `requests` integration extra and aligned the
  full-test CI jobs with the adapter and LLM SDK dependencies they import.
- Fixed Doctrine metrics parsing of Git UTC timestamps on Python 3.8–3.10 and
- tracked the Doctrine/Claude wiring required by its repository tests.
- Added a process-local guard and bounded retry around durable record leases so
  concurrent local store instances serialize reliably on Windows while
  externally held leases still fail closed.
- Pinned checked-in JSON to LF line endings so the Doctrine canonical-byte
  gate remains stable across platform checkouts.

### Release hardening

- **Strict structured-output JSON parsing**: structured and typed output now
  reject non-standard `NaN`/`Infinity` constants and normalize JSON decoder
  recursion failures to the existing `STRUCTURED_OUTPUT_INVALID_JSON` error;
  valid finite JSON behavior and public signatures remain unchanged.

- **Bounded retrieval citation tool**: `create_retrieval_tool()` adapts an
  existing lexical backend into a read-only model tool with bounded UTF-8
  queries, deterministic source URI/title citations, metadata-minimal results,
  whole-output byte limits, and generic fail-closed backend errors. Retrieved
  text remains data only; vector query embedding, corpus authorization,
  managed stores, and network retrieval remain host-owned.

- **Bounded vector retrieval tool**: `create_vector_retrieval_tool()` composes
  one caller-owned synchronous `EmbeddingProvider` call with one local vector
  search and reuses the bounded citation envelope, output limits, and generic
  fail-closed error boundary. Provider/model selection, async embedding,
  corpus authorization, managed stores, and network retrieval remain
  host-owned; embedding vectors are never exposed to the model.

- **Async bounded vector retrieval tool**: `create_async_vector_retrieval_tool()`
  composes one awaited caller-owned `AsyncEmbeddingProvider` call with one
  executor-backed local vector search and the same bounded citation envelope,
  output limits, and generic fail-closed error boundary. The tool is
  explicitly async-only; provider/model selection, retries, corpus
  authorization, managed stores, and network retrieval remain host-owned.

- **Async bounded document ingestion**: `AsyncDocumentConnector` and
  `ingest_documents_async()` provide one-page-at-a-time async connector
  ingestion while reusing bounded document/cursor validation, duplicate-ID and
  stalled-cursor checks, checkpointing, rate limits, sink errors, and
  redaction. Existing synchronous sink, checkpoint, and rate-limiter callbacks
  run in the default executor; page checkpoints remain explicitly
  at-least-once, normal task cancellation propagates, and async sinks,
  providers, network adapters, retries, and exactly-once effects remain
  host-owned or outside this contract.

- **Restricted host-owned HTTP transport**: event, approval, human-input, and
  workflow clients now open requests through an HTTP(S)-only stdlib opener
  that rejects file/custom schemes, cross-origin redirects, credentialed
  redirect targets, and HTTPS downgrade redirects while preserving bounded
  timeouts and existing typed failure handling.

- **Durable local lexical retrieval**: `FileLexicalRetriever` persists
  validated source documents in a bounded versioned JSON file, rebuilds the
  deterministic lexical index after restart, refreshes across instances, and
  serializes mutations with the existing cross-process file lease. Writes are
  atomic and storage failures fail closed without exposing host exception text.

- **Durable local vector retrieval**: `FileVectorRetriever` persists
  validated source documents and caller-supplied per-chunk embeddings in a
  bounded versioned JSON file, rebuilds the deterministic cosine index after
  restart, refreshes across instances, and serializes mutations with a local
  file lease. Embedding generation remains host-owned; writes are atomic and
  storage failures fail closed without exposing host exception text.

- **Trusted local task worker**: `TrustedTaskWorker` now connects registered
  host-owned handlers to bounded in-memory and file-backed task lifecycle
  transitions, with task-type/capability filtering, execution bounds, and
  explicit trusted-only/non-sandbox semantics. Existing queue polling remains
  compatible when no task-type filter is supplied.

- **Core distribution scope guard**: release workflow tests now assert that
  `VERSION` and the included test package match the imported package version,
  and that the core manifest excludes the separately versioned demo and n8n
  integration trees.

- **Whole-package type-boundary closure**: the final invocation-store and
  remote handoff typing diagnostics are narrowed or annotated without runtime
  behavior changes, suppressions, or new dependencies. The authoritative
  `mypy maple/ --ignore-missing-imports` audit now passes.

### Fixes

- **Explicit native run-ID validation**: workflow and durable-agent starts now
  distinguish an omitted `run_id` (`None`) from an explicitly empty or invalid
  value, preserving generated IDs only for omitted input and rejecting invalid
  input before checkpoint or model work.

- **Synchronous judge awaitable cleanup**: synchronous evaluation and
  calibration reject awaitable judge results with an actionable async-entry
  point and close disposable coroutine-like results before returning the
  typed per-case error.

- **Explicit session ID validation**: `create(session_id="")` and `fork(...,
  new_session_id="")` now return `INVALID_IDENTIFIER` instead of silently
  generating an unnamed session or branch. Omitting the optional ID (`None`)
  retains the documented generated-ID behavior, and invalid input cannot
  mutate either built-in session store.

### Additions

- **Bounded session history and forking**: `InMemorySessionStore` and
  `FileSessionStore` retain bounded version-ordered snapshots through
  `history()` and create independent version-zero branches through `fork()`.
  File stores use one atomic history envelope and read legacy direct snapshots
  without rewriting them during inspection. History and branches are data-only;
  they never execute or replay stored messages or external effects.

- **Bounded provider-neutral judge calibration**: `EvalCalibrationCase`,
  `EvalCalibrationResult`, `EvalCalibrationReport`, and synchronous/asynchronous
  `EvaluationHarness.calibrate(...)` methods compare host-supplied judge
  decisions with bounded caller-supplied human labels, reporting deterministic
  agreement and optional score mean absolute error. Observations and rationales
  remain redacted and bounded; provider orchestration, judge training, threshold
  tuning, hosted persistence, and semantic/statistical claims remain separate.

- **Offline provider completion contracts**: deterministic OpenAI-compatible
  and Anthropic sync/async fixtures now cover payload mapping, multimodal
  inputs, tool calls, stop reasons, and usage normalization. Completion
  parsers reject malformed tool arguments and present malformed usage metadata
  with `LLM_PROVIDER_RESPONSE_INVALID` before tool execution or usage
  accounting; live SDK/service compatibility remains separate.

- **Bounded provider failover**: `ProviderRouter.create(..., failover=True)`
  can return an opt-in `FallbackLLMProvider` that makes at most eight
  completion attempts in deterministic capability order for classified
  transient errors, with sync/async support and fail-fast non-transient errors.
  Native streaming, health-aware routing, distributed coordination, and
  exactly-once side effects remain outside the contract.

- **Bounded code-block artifact materialization**: `CodeBlock.sha256` and
  `materialize_code_block(...)` preserve exact UTF-8 code bytes and stable
  block index/language metadata through the existing content-addressed
  artifact stores. The helper is data-only; execution, sandboxing, and remote
  distribution remain outside the contract.

- **Owner-safe remote task start**: authenticated workers can call
  `RunClient.start_task(...)` through `POST /v1/tasks/{task_id}/start` under
  `task:start` to transition their assigned task to `RUNNING`. The queue
  records `started_at` and remains authoritative for ownership/state conflicts;
  leases, heartbeat expiry, scheduling, and automatic execution remain outside the
  contract.

- **Authenticated remote task queue statistics**: `RunClient.task_queue_stats()`
  reads fixed finite counters and timing/throughput values through
  `GET /v1/tasks/stats` under `task:read`. Malformed optional queue statistics
  fail closed, and the route does not expose task payloads/results or claim a
  distributed monitoring snapshot.

- **Owner-safe task heartbeat telemetry**: `RunClient.heartbeat_task()` and
  `TaskQueue.heartbeat_task()` record a monotonic activity timestamp for the
  recorded owner of `ASSIGNED` or `RUNNING` work through `task:heartbeat`.
  The signal is persisted by `FileTaskQueue`, remains compatible with legacy
  records, and does not provide lease renewal, expiry, reassignment,
  distributed liveness, or exactly-once effects.

- **Owner-safe remote task retry**: authenticated workers can call
  `RunClient.retry_task(...)` through `POST /v1/tasks/{task_id}/retry` under
  `task:retry`. Only failed work owned by the assigned agent is requeued, with
  existing retry-count and queue-capacity bounds preserved. Automatic retry,
  scheduling, lease control, and distributed coordination remain outside the
  contract.

- **Owner-safe remote task cancellation**: authenticated workers can call
  `RunClient.cancel_task(...)` through `POST /v1/tasks/{task_id}/cancel` under
  `task:cancel`. Queue-side ownership checks allow queued work or the recorded
  owner of assigned/running work to cancel, while terminal tasks and mismatched
  owners fail closed. Force termination, lease revocation, retries, and
  distributed cancellation remain outside the contract.

- **Non-blocking remote claim-next**: authenticated task workers can call
  `RunClient.claim_next_task(...)` to select bounded compatible work by
  priority, creation time, and task ID through `POST /v1/tasks/claim-next`.
  Queue-side ownership races are retried only across the bounded candidate
  set, and no work returns an explicit empty task envelope. Blocking polling,
  worker liveness, fairness, distributed scheduling, and exactly-once effects
  remain outside the contract.

- **Authenticated remote task-queue control**: optional `RunServer(task_queue=...)`
  and `RunClient` methods expose bounded submit/list/inspect/claim/complete/fail
  operations under separate `task:*` scopes. Existing queue ownership and
  principal agent/capability policies remain authoritative; queue internals are
  redacted from errors. Heartbeat expiry, distributed scheduling, automatic
  retry, handler execution, and exactly-once external effects remain outside
  the contract.

- **Durable local task queue**: `FileTaskQueue` persists bounded JSON task
  records through atomic replacement behind a local cross-process fence,
  retains terminal history across restart, and returns interrupted
  `ASSIGNED`/`RUNNING` work to `QUEUED` with explicit at-least-once semantics.
  Malformed, oversized, fence-contended, and persistence-failed operations
  fail closed; distributed scheduling, automatic retry, hosted queues, and
  exactly-once external effects remain outside the contract.

- **Bounded deterministic trace scoring**: `TraceEvalCase` and
  `EvaluationHarness.run_trace(...)` compare versioned identifier-free span
  fixtures by positional name, status, and parent structure. Native
  `TraceSpan` values are projected without IDs, timestamps, or attributes;
  malformed/oversized traces and below-threshold scores fail closed. Semantic
  faithfulness, provider judges, calibration, hosted aggregation, and trace
  persistence remain outside the local contract.

- **Bounded remote event/trace search**: authenticated event readers can query
  the retained redacted window by exact `trace_id`, `run_id`, or `event_type`
  with bounded results, sequence cursors, typed filter errors, and explicit
  cursor expiry. Arbitrary payload queries, fleet-wide indexes, hosted
  aggregation, and distributed search remain outside the local contract.

- **Bounded route-policy validation**: direct `AgentRegistry.route(...)`
  callers now receive typed `AGENT_ALLOWLIST_INVALID` errors for malformed,
  duplicate, oversized, or unhashable `allowed_agent_ids` values before
  registry lookup or handler invocation. `None`, valid exact iterables, and
  empty allowlists preserve their existing behavior.

- **Host-owned token-to-principal resolution**: RunServer can resolve each
  bounded bearer token to a distinct Principal, applying the selected scopes
  and agent-target policy to the request. Resolver rejection, exceptions,
  invalid results, and malformed credentials fail closed with generic 401;
  token issuance, federation, tenancy, and revocation remain host-owned.

- **Least-privilege agent target policy**: the host-configured `Principal`
  accepts bounded exact `allowed_agent_ids` and `allowed_capabilities`
  allowlists. Agent discovery filters denied descriptors, named-agent routes
  deny before body parsing, and capability routes deny before routing or
  idempotency claims. Token issuance, identity federation, tenancy, and
  dynamic policy evaluation remain outside this local contract.

- **Optional cross-process notification drain fencing**: notification outboxes
  can use a caller-owned `FileLeaseManager` and bounded TTL to fence competing
  local drainers. Acquisition denial is typed and makes no target call;
  release failures preserve the committed drain report. No-lease behavior,
  automatic renewal, distributed queueing, and exactly-once effects remain
  unchanged or outside this slice.

- **Durable notification outbox**: optional
  `FileHumanInputNotificationOutbox` and
  `FileApprovalNotificationOutbox` adapters provide bounded atomic local
  enqueue, deterministic canonical deduplication, restart loading, and
  explicit drain reports for the existing notifier hooks. Failures remain
  pending, delivered records are retained, and queue limits fail closed;
  automatic workers/retries, distributed leases, purge, hosted identity, and
  exactly-once effects remain outside the contract.

- **Remote approval push delivery**: `ApprovalNotification`,
  `HttpApprovalNotifier`, optional in-memory/file-store notifier hooks, and the
  authenticated `POST /v1/approvals/notifications` route connect approval
  lifecycle events across processes under the distinct `approval:notify`
  scope. Notifications include bounded tool arguments but omit execution
  outcomes; sender/receiver acknowledgement, HTTPS policy, typed failures, and
  one-attempt/no-retry semantics are explicit. Durable queues, identity
  federation, and exactly-once effects remain outside this slice.

- **Remote human-input push delivery**: `HttpHumanInputNotifier` and the
  authenticated `POST /v1/interactions/notifications` route connect persisted
  human-input lifecycle notifications across processes under the distinct
  `interaction:notify` scope. Notifications are bounded and omit response
  values; sender/receiver acknowledgements, HTTPS policy, typed failures, and
  one-attempt/no-retry semantics are explicit. Approval push delivery,
  durable queues, identity federation, and exactly-once effects remain outside
  this slice.

- **Authenticated remote durable checkpoint transfer**: compatible hosts can
  export complete JSON-safe non-terminal agent checkpoints and restore them
  through additive `RunClient` methods under the distinct `agent:restore`
  scope. Route/store identity checks, bounded parsing, destination CAS fencing,
  terminal-state rejection, and metadata-only restore receipts are enforced;
  no handler execution, automatic retry, distributed scheduling, or
  exactly-once external-effect guarantee is introduced.

- **Release automation hardening**: GitHub release workflows now require a
  human-created version tag that matches package metadata and a changelog
  heading; workflow dispatch can no longer bump or push `main`, and manual
  Test PyPI publication requires an explicit confirmation value.

- **Pinned workflow actions**: all GitHub Actions used by CI, security,
  performance, packaging, and publication workflows now resolve to reviewed
  immutable commit SHAs with human-readable release comments.

- **Opt-in remote handoff idempotency binding**: `RemoteHandoffTarget` can
  send an explicit persisted `handoff_id` as both the remote `run_id` and
  `idempotency_key`, allowing a receiver configured with the bounded
  invocation store to replay a matching response without a second handler
  call. The flag is disabled by default and requires an explicit handoff ID;
  no distributed coordination or exactly-once external-effect guarantee is
  introduced.

- **Bounded agent-invocation idempotency**: named-agent and capability-routed
  `RunClient` calls accept an optional bounded `idempotency_key`. A configured
  in-memory or atomic fenced file store claims before handler execution and
  replays matching completed success or error envelopes, while concurrent and
  conflicting requests fail closed. Requests without a key preserve the
  existing wire and execution path; distributed coordination, automatic
  retries, and exactly-once external effects remain outside the contract.

- **Bounded agent capability discovery and routing**: `AgentRegistry` now
  retains bounded public capability labels, exposes deterministic descriptor
  listing, and routes exact capability requests to the lexicographically first
  match. Authenticated `RunServer`/`RunClient` listing and raw/typed routing
  methods are available, and native adapters can advertise capabilities.
  Routing performs no retry, failover, load balancing, scheduling, identity
  federation, push delivery, or exactly-once side-effect handling.

- **Native autonomous-agent remote transport adapter**: `AutonomousAgentRemoteAdapter`
  binds a native agent's caller-owned `AgentRunStore` to `AgentRegistry` and
  registers sanitized start/resume callbacks for authenticated remote runs.
  The adapter does not synthesize or transfer checkpoints, infer cancellation,
  add retries, or claim distributed routing, scheduling, push delivery, or
  exactly-once effects.

- **Typed remote agent-run lifecycle**: additive `RunClient` start, resume,
  and cooperative-cancel methods now normalize authenticated remote envelopes
  into validated `AgentRun` values. Existing raw dictionary methods remain
  compatible; malformed identities and unexpected cancel statuses fail closed.
  Remote persistence, retries, scheduling, push delivery, and exactly-once
  effects remain outside the contract.

- **Authenticated remote handoff payload delivery**: `RemoteHandoffTarget`
  adapts the existing bounded `RunClient.run_agent(...)` contract into
  `create_handoff_tool(...)`, forwarding only allowlisted task/context and
  binding an explicit local `handoff_id` to the remote run ID. Sync and async
  callers receive the same bounded completed-result shape; malformed,
  unauthorized, incomplete, and transport failures are normalized without raw
  payloads. Retries, remote durable restore, scheduling, push delivery, and
  exactly-once effects remain outside the contract.

- **Durable receiver-side event deduplication**: authenticated event receivers
  can use `FileEventDeduplicationStore` to persist bounded source claims and
  completed redacted destination events across local process restarts. Atomic
  writes and a durable local lease fence concurrent operations; expiry,
  capacity, multi-node coordination, and exactly-once external effects remain
  outside the contract.

- **Authenticated remote handoff result delivery**: `RunClient.complete_handoff`
  can submit a bounded JSON result through the authenticated completion route,
  and `get_handoff_result()` can retrieve it through the explicit
  `handoff:result` scope. Ordinary handoff inspection remains result-redacted;
  task/context contents, automatic retries, push notifications, scheduling,
  and exactly-once effects remain outside the transport contract.

- **Opt-in delegated child-run lifecycle**: `create_agent_tool` can now accept
  `persist_child_run=True` with a caller-owned bounded `child_run_id`, pass it
  to a native child run, and call the matching sync/async resume API when the
  child reports that the ID already exists. Existing defaults and legacy child
  adapters remain unchanged; completed terminal replay, remote routing,
  scheduling, hard cancellation, and exactly-once effects remain separate.

- **Opt-in durable handoff-result replay**: `create_handoff_tool` can now
  persist a bounded successful result in the local `InMemoryHandoffStore` or
  `FileHandoffStore` and replay it on a matching explicit `handoff_id` without
  invoking the target again. Sync and async paths share the same ownership and
  cancellation boundaries; failed, cancelled, active, result-less, and
  malformed records do not replay, older records remain loadable, and the
  authenticated remote handoff API remains digest-only. In-flight child-run
  restore, remote result delivery, and exactly-once effects remain separate.

- **Opt-in agent-as-tool result replay**: `create_agent_tool` now exposes the
  existing `replay_policy` contract so trusted, non-approval manager calls can
  reuse bounded successful child results from a parent `ExecutionJournal` after
  a local checkpoint crash window. Sync and async parent paths preserve the
  regenerated tool-call ID; child-run restore, handoff replay, failed/cancelled
  replay, and exactly-once external effects remain separate.

- **Cooperative cancellation through local delegation**: `Tool` handlers can
  explicitly opt into receiving a caller-owned `CancellationToken`, and the
  agent-as-tool and handoff helpers forward that token to signature-compatible
  native child targets in sync and async paths. Legacy targets remain
  compatible; executor-backed handler injection, hard termination, remote
  cancellation, and exactly-once effects remain outside this contract.

- **Cooperative native agent-run cancellation**: sync and async native goal
  and resume entry points now accept the existing `CancellationToken`, stop
  future ReAct turns, propagate cancellation to tools and trusted executors,
  persist active durable runs as terminal `cancelled` checkpoints, and emit
  bounded `run.cancelled` metadata. Cancellation does not hard-kill provider
  calls or ordinary handlers; paused pending interactions remain unchanged if
  cancellation is requested before resolution, and external effects remain
  at-least-once.

- **Authenticated agent-run history inspection**: the local control plane now
  exposes bounded retained checkpoint history through `RunClient` with the
  existing `agent:read` scope and metadata-only responses. Legacy stores,
  cross-agent access, malformed limits, and missing stores fail with typed
  errors; the route does not restore, replay, or claim exactly-once effects.

- **Bounded durable agent-run history**: built-in in-memory and file-backed
  run stores now retain version-ordered checkpoint snapshots through an
  optional `history()` contract. File stores persist bounded history in an
  atomic `.history` sidecar with fail-closed corruption checks; history is
  inspection-only and does not claim replay, restore, or exactly-once effects;
  restarting with a smaller retention bound trims the active history window.

- **Fail-closed pending-request tool correlation**: sync and async durable run
  resume now verify a pending approval or human-input record's `tool_call_id`
  against the persisted tool-result placeholder before executing or consuming
  anything. A mismatch returns `RUN_PENDING_TOOL_MISSING` without side effects
  or request consumption.

- **Fail-closed durable run checkpoint state**: in-memory and file-backed
  agent-run stores now reject checkpoints with both pending interaction IDs,
  missing a pending ID while paused, or carrying one while running or
  terminal. Rejection occurs before the existing checkpoint is mutated;
  distributed recovery and exactly-once side effects remain outside the local
  contract.

- **Fail-closed episodic search**: `EpisodicMemory.search()` now bounds
  queries and result limits, rejects invalid caller input, propagates state
  errors, and rejects malformed stored histories instead of hiding failures.

- **Bounded global task queue admission**: `TaskQueue` now validates a
  `1..100,000` capacity and enforces it across all priority queues. Cancelled
  or completed stale queue tuples are discarded before assignment, and a full
  requeue fails before changing the task state.

- **Lifecycle-safe local task scheduling**: `TaskQueue.assign_task()` now
  atomically claims queued tasks for one agent, while `TaskScheduler` rejects
  duplicate ownership and physically requeues scheduler assignment failures
  through the existing bounded retry path.

- **Fail-fast scheduler policy bounds**: `SchedulingPolicy` now rejects
  unknown strategies, invalid concurrency limits, non-finite or out-of-range
  scheduling intervals, and non-boolean preemption flags before worker start.

- **Ownership-checked task completion**: `TaskQueue.complete_task()` now
  records terminal completion only for the assigned agent from `ASSIGNED` or
  `RUNNING`; `TaskScheduler.task_completed()` releases local load only after
  that queue transition succeeds.

- **Atomic task reassignment**: `TaskQueue.reassign_task()` now gives local
  rebalancing an ownership-transfer boundary for `ASSIGNED` tasks, while
  `RUNNING` tasks and stale or mismatched owners remain protected.

- **Atomic scheduler capacity admission**: `TaskScheduler` now reserves
  per-agent capacity before the queue claim and rolls back rejected claims, so
  concurrent schedulers cannot over-admit past the configured limit.

- **Ownership-checked task failure**: `TaskQueue.fail_task()` now records a
  bounded failure error only for the assigned agent from `ASSIGNED` or `RUNNING`;
  `TaskScheduler.task_failed()` releases local capacity only after acceptance,
  while retry remains an explicit `requeue_task()` operation.

- **Bounded episodic memory**: `EpisodicMemory` now validates bounded task
  IDs and serialized event size, retains a configurable newest-event window
  per task, rejects malformed or oversized records before persistence, and
  propagates store/state errors instead of silently replacing unreadable data.

- **Fail-closed memory archiving**: `MemoryManager.summarize_and_archive()`
  now propagates typed episodic persistence failures and preserves working
  memory until the summary archive succeeds.

- **Bounded working-memory admission**: `WorkingMemory` validates bounded
  budgets, UTF-8 keys and content, and finite relevance metadata before
  mutation. It bounds memory to 1,000,000 estimated tokens and 4,096 entries,
  rejects an entry that cannot fit without evicting existing context, and
  preserves oldest-entry eviction for accepted entries.

- **Explicit async-completion capability routing**: provider descriptors can
  declare `ProviderCapabilities(async_completion=True)`, and callers can use
  `ProviderRequirements(async_completion=True)` to reject providers that only
  offer the synchronous compatibility fallback. MAPLE does not infer this
  capability from arbitrary methods.

- **Native async provider completion**: built-in OpenAI-compatible and Anthropic
  adapters now await their optional async SDK clients from `complete_async(...)`.
  SDKs without an async client retain the explicit base-provider synchronous
  fallback for compatibility; MAPLE makes no non-blocking, retry, provider
  selection, or concurrency claim for that fallback.

- **Bounded principal scopes for the local control plane**: configure a
  `Principal` on an authenticated `RunServer` to authorize known health,
  workflow, agent, approval, interaction, handoff, and event routes with exact
  or family scopes before request bodies are read. Missing scopes return a
  bounded `403`; legacy bearer-token servers remain wildcard-compatible.
  Identity issuance, TLS, tenancy, per-agent delivery, and hosted policy
  remain outside the contract.

- **Bounded multimodal image content**: `ChatMessage` now accepts bounded
  text/image parts through `ImageContent`, with HTTPS or validated base64 data
  URI sources. OpenAI-compatible and Anthropic adapters format supported
  inputs, session/run persistence keeps image parts JSON-safe, and
  `ProviderRequirements(image_input=True)` enables explicit capability
  routing. MAPLE performs no media fetch or execution; audio/video and
  provider-specific transcoding remain separate.

- **Bounded agent-as-tool delegation**: `create_agent_tool(...)` lets a
  manager agent invoke a specialist through the normal `Tool` surface while
  retaining orchestration ownership. Results are reduced to bounded
  agent/goal/status/result fields, optional context is explicitly allowlisted,
  sync and declared async target contracts are supported, and approval is
  enabled by default. Remote routing, child-run replay, retries, and
  exactly-once effects remain outside the local contract.

- **Bounded guardrail lifecycle events**: `run_guardrails(...)` can report
  ordered `started`, `passed`, `rejected`, and `failed` transitions through
  safe metadata, and agent event streams attach local run/span correlation
  without copying guarded values or raw callback errors.

- **Bounded connector rate limiting**: `ingest_documents(...)` accepts an
  optional host-owned `DocumentConnectorRateLimiter`; the in-memory trailing
  window implementation admits bounded fetches and returns a sanitized typed
  denial before connector activity. It never sleeps, retries, or selects a
  provider, and remote/provider-specific backoff remains host-owned.

- **Bounded durable retrieval cursor checkpoints**: `ingest_documents(...)`
  can resume from host-owned in-memory or atomic file checkpoints with strict
  revision fencing and a bounded cursor payload. Completed streams short-circuit
  safely, corrupt state fails closed, and checkpoint advancement occurs only
  after sink writes, preserving explicit at-least-once semantics. Managed-store
  adapters, connector-specific rate limits, retries, transactions, and rollback
  remain outside the contract.

- **Bounded async evaluation judges**: `EvaluationHarness.run_async(...)` now
  accepts synchronous or awaitable runners and host-owned judges in deterministic
  case order, reusing the existing validation/redaction bounds and preserving
  typed per-case failures. Provider selection, retries, calibration, and hosted
  evaluation remain outside the contract.

- **Bounded approval trace correlation**: durable approval requests now retain
  optional bounded `trace_id`/`span_id` context from their creating model span;
  pending errors and normal sync/async tool lifecycle events expose the local
  join without copying prompts, arguments, or results. Hosted trace search and
  principal identity remain separate.

- **Bounded remote event deduplication**: opt-in authenticated receivers can
  use `InMemoryEventDeduplicationStore` with stable `source_id` and source
  sequence values from `HttpEventBatchSender` or `RunClient.publish_events(...)`.
  Matching retries replay the existing redacted destination event; conflicts
  and concurrent claims fail closed. Capacity, TTL, restart, distributed
  durability, and exactly-once effects remain outside the contract.

- **Whole-package type-gate hardening**: explicit `Result` narrowing, host/store
  boundary casts, and executor callback annotations close the authoritative
  `mypy maple/ --ignore-missing-imports` gate without changing runtime behavior.

- **Bounded event-forwarder scheduling**: `EventForwarderScheduler` adds an
  explicit opt-in local polling worker over `EventForwarder` with one owned
  non-daemon worker, one active tick, finite intervals, and a bounded batch
  budget per tick. `run_once()` supports deterministic host polling;
  cooperative stop timeouts and sanitized lifecycle metrics are surfaced.
  There is no implicit retry, persistent queue, remote deduplication,
  cross-process scheduling, hosted aggregation, or exactly-once claim.

- **Bounded structured evaluation trajectories**: `EvalTrajectoryStep` and
  `EvalCase.expected_trajectory` can assert JSON-safe tool arguments, results,
  status, and duration in versioned local fixtures. Observed trajectories are
  redacted and bounded before report or judge exposure; the existing name-only
  observation form remains compatible, and hosted trace scoring or semantic
  faithfulness is not claimed.

- **Bounded durable event forwarding**: `EventForwarder` reads at most 100
  events from a host-owned `EventStream`, sends them through the authenticated
  `HttpEventBatchSender`, and persists only the contiguous acknowledged prefix
  through `InMemoryEventCursorStore` or fenced atomic `FileEventCursorStore`.
  Cursor expiry, malformed acknowledgements, transport failures, and cursor
  persistence failures remain visible; delivery is explicit at-least-once with
  no implicit retry, remote queue, or exactly-once claim.

- **Bounded authenticated event batching**: `RunServer` and `RunClient` now
  support authenticated `POST /v1/events/batch` and `publish_events(...)` for
  1–100 event envelopes with request-order submission, stream-owned redaction
  and sequence assignment, and indexed per-item published/failed outcomes.
  Malformed batch structure fails before attempts; partial success is explicit,
  with no implicit retry, deduplication, remote queue, or exactly-once claim.

- **Bounded durable event journal**: `EventStream` can now attach a host-owned
  `FileEventJournal` that atomically persists already-redacted events under a
  bounded JSON window and fencing lease, then rehydrates retained events and
  sequence continuity after restart. Malformed, oversized, non-monotonic, or
  failed journal operations fail closed before callbacks or exporter delivery;
  remote aggregation, batching, and exactly-once delivery remain outside the
  contract.

- **Bounded authenticated approval control transport**: `RunServer` and
  `RunClient` can now expose an authenticated `ApprovalStore` for bounded
  pending-list, inspection, and approve/deny decision operations with optional
  edited arguments. The transport never consumes or executes an approval and
  does not claim hosted identity, notifications, scheduling, tenancy, or
  exactly-once effects.

- **Bounded durable approval-outcome replay**: built-in in-memory and atomic
  file approval stores can record one bounded terminal tool outcome after a
  consumed approval. Direct calls and sync/async durable run resume replay a
  recorded result without invoking the handler again; consumed approvals with
  no recorded outcome fail closed as effect-uncertain, and no exactly-once
  external side-effect guarantee is claimed.

- **Bounded document connector ingestion**: hosts can provide cursor-based
  document pages to `ingest_documents(...)` and an explicit retrieval sink.
  Page, document, batch-count, cursor-progress, duplicate-ID, and source
  validation remain bounded and fail closed; connector/sink failures are typed
  and redacted, with no implicit network, retry, transaction, or rollback.

- **Provider-neutral retrieval reranking**: bounded lexical or vector hit
  candidates can now pass through a host-supplied `RetrievalReranker` without
  adding a model dependency or implicit network call. The helper validates
  finite scores, preserves source references and original scores, uses stable
  tie-breaking, and redacts callback failures; semantic faithfulness remains a
  separate evaluation concern.

- **Authenticated cooperative agent-run cancellation**: `AgentRegistry` now
  accepts an explicit `cancel_handler`, and `RunServer`/`RunClient` expose a
  bounded authenticated cancel route that requires a typed `cancelled`
  `AgentRun` result. The host remains responsible for token propagation,
  checkpoint state, cleanup, retries, and exactly-once side-effect policy.

- **Bounded authenticated event inspection**: the dependency-free
  `RunServer`/`RunClient` contract can now read retained, already-redacted
  events through cursor-based `GET /v1/events` batches. Strict `after`/`limit`
  query validation and explicit `EVENT_CURSOR_EXPIRED` responses preserve the
  host stream's bounded retention semantics; durable replay, remote search,
  batching, and fleet aggregation remain outside the contract. Validation
  reports `37 passed` for event/server coverage and `346 passed` for autonomy;
  no publication was performed.
- **Bounded authenticated event ingestion**: the dependency-free
  `RunServer`/`RunClient` contract can now receive one event at a time into a
  host-owned `EventStream`. The receiver assigns local sequence/timestamp
  values and re-applies the stream's redaction and payload limits; the existing
  `HttpEventExporter` can target the route for a local round trip. Batching,
  durable replay, fleet aggregation, and remote trace search remain outside
  the contract. Combined event/server validation reports `36 passed in
  10.07s`, the autonomy suite reports `345 passed`, and the clean package
  candidate builds and passes Twine checks. No publication was performed.
- **Bounded authenticated handoff transport**: the dependency-free
  `RunServer`/`RunClient` contract can expose a host-owned `HandoffStore` for
  digest-only create, inspect, list, accept, complete, and fail transitions.
  Existing validation, ownership conflicts, terminal state, and file-backed
  fencing remain authoritative; raw task/context delivery, principal scopes,
  retries, scheduling, and exactly-once external effects remain outside the
  contract.
- **Bounded authenticated agent-run transport**: hosts can register named
  synchronous agent handlers with `AgentRegistry` and invoke them through the
  dependency-free `RunServer`/`RunClient` contract. Task/context/session/run
  inputs, JSON-safe `AgentRun` envelopes, handler identity, response size, and
  exception boundaries are validated; attaching the registry requires bearer
  authentication. An explicit `resume_handler` plus `agent_run_store` now add
  authenticated redacted checkpoint inspection and resume without exposing
  messages or reasoning traces. The client does not retry, and remote
  scheduling, cancellation, retries, principal scopes, event aggregation, and
  exactly-once external effects remain separate host-owned boundaries.
- **Bounded host-supplied session compaction**: built-in in-memory and atomic
  file-backed session stores can replace older messages with an explicit
  bounded summary plus a retained recent tail under optimistic version control.
  Compaction is atomic, typed, provider-neutral, and never calls an LLM or runs
  automatically; automatic/token-aware summarization remains outside the
  contract.
- **Bounded agent tool-result replay**: explicitly opted-in tools can set
  `replay_policy="reuse_success"` and reuse successful results recorded in the
  existing bounded in-memory or file execution journal after a durable-run
  crash window. Invocation identity is deterministic and excludes regenerated
  provider call IDs; sync and async paths are covered, malformed journal data
  fails closed, and journal persistence failures warn that an effect may have
  occurred. Approval and human-input tools retain their existing ownership
  contracts. This remains at-least-once and does not claim exactly-once
  external effects. Autonomy validation reports `331 passed in 10.47s`; the
  tracked application regression reports `1294 passed, 1 skipped`, and the
  clean candidate package passes build and Twine checks.
- **Composable bounded sub-workflows**: workflows can register another
  `Workflow` as a node with explicit parent-to-child and child-to-parent state
  maps. Child checkpoint stores remain authoritative; deterministic child run
  IDs support pause/resume and reuse of completed child work after parent
  journal recovery. Mapping and state boundaries are bounded and typed;
  distributed scheduling and exactly-once external effects remain outside the
  contract. Focused validation reports `31 passed in 4.62s`; the tracked
  application regression reports `1290 passed, 1 skipped in 234.57s`. Clean
  package candidate `338650a` rebuilt wheel/sdist `1.1.3`, both Twine checks
  passed, the sdist contains `531` entries, required files are `6/6`,
  workspace-only audit is `0`, and a fresh no-dependency wheel smoke test
  imported `Workflow` and `add_subworkflow`. Dependency-governance veto
  remains open; no publication was performed.
- **Bounded authenticated human-input transport**: the existing dependency-free
  loopback `RunServer`/`RunClient` contract can now list, inspect, respond to,
  reject, continue, and consume durable human-input requests when a
  `HumanInputStore` is configured; configuring the store requires a server
  bearer token, which protects every route. The store remains authoritative for
  JSON Schema validation, actor
  authorization, leases, notifications, and one-time consumption. Hosted
  identity, TLS termination, automatic scheduling, and exactly-once effects
  remain host-owned. Focused validation reports `19 passed in 5.17s`; the
  tracked application regression reports `1283 passed, 1 skipped in 275.08s`.
  Clean package candidate `b8a252a` rebuilt wheel/sdist `1.1.3`, both Twine
  checks passed, the sdist contains `528` entries, required files are `6/6`,
  and workspace-only audit is `0`. Dependency-governance veto remains open; no
  publication was performed.
- **Bounded HTTP event exporter**: added optional dependency-free
  `HttpEventExporter` for synchronous POST delivery of already-redacted event
  envelopes with bounded request/response sizes, finite timeout, optional
  bearer headers, HTTPS enforcement for non-loopback endpoints, and no
  automatic retry or persistence. Export failures remain isolated from runs;
  batching, durable replay, fleet aggregation, and hosted trace search remain
  host-owned. Focused validation reports `22 passed in 4.46s`; the tracked
  application regression reports `1279 passed, 1 skipped in 212.83s`. Clean
  package candidate `b4e7167` rebuilt wheel/sdist `1.1.3`, both Twine checks
  passed, the sdist contains `525` entries, required files are `6/6`, and
  workspace-only audit is `0`. Dependency-governance veto remains open; no
  publication was performed.
- **Bounded workflow HTTP transport**: added dependency-free `RunClient`
  support for health, workflow run, resume, and inspection calls with request,
  URL, and response bounds, typed transport errors, and optional bearer
  authentication. `RunServer(auth_token=...)` validates every route with a
  constant-time comparison while retaining loopback-only binding. Clean package
  candidate `c7fe5bd` rebuilt wheel/sdist `1.1.3`, both Twine checks passed, the
  sdist contains `522` entries, required files are `6/6`, and workspace-only
  audit is `0`. TLS, tenancy, remote scheduling, streaming delivery, and
  exactly-once effects remain host-owned. No publication was performed.
- **Bounded local latency percentiles**: `EventStream.metrics()` and
  `SpanRecorder.metrics()` now expose deterministic integer p50/p95/p99 views
  from bounded recent sample rings, while preserving existing totals, maxima,
  averages, and failure counters. Focused validation reports `51 passed in
  0.41s`; the tracked application regression reports `1273 passed, 1 skipped
  in 255.46s`. Clean package candidate `0ac263b` rebuilt wheel/sdist `1.1.3`,
  both Twine checks passed, the sdist contains `519` entries, required files
  are `6/6`, and workspace-only audit is `0`. Remote aggregation, dashboards,
  exporter delivery, and dependency-governance disposition remain open. No
  publication was performed.
- **Bounded model/provider retries**: added opt-in `ModelRetryPolicy` support
  for sync and async autonomous model requests, with capped backoff, exact
  retryable error types, conservative OpenAI/Anthropic exception
  classification, and metadata-only `model.retry_scheduled` events. Tools are
  not replayed by model retries and permanent/provider-installation failures
  remain fail-fast. Focused validation reports `48 passed in 0.52s`; the
  tracked application regression reports `1273 passed, 1 skipped in 250.94s`.
  Clean package candidate `1ff12ce` rebuilt wheel/sdist `1.1.3`, both Twine
  checks passed, the sdist contains `516` entries, required files are `6/6`,
  and workspace-only audit is `0`. Remote scheduling, circuit-integrated
  coordination, and dependency-audit disposition remain open. No publication
  was performed.
- **Durable parallel-branch workflow retries**: fan-out branches now use the
  configured bounded `RetryPolicy`, persist per-branch retry counts and due times
  in checkpoints, retry only pending branches in bounded waves, and expose
  `retry_count` to branch handlers. Exhaustion remains typed as
  `NODE_RETRY_EXHAUSTED`; external effects remain at-least-once and require
  idempotent handlers. Focused validation reports `24 passed in 0.32s`; the
  tracked application regression reports `1267 passed, 1 skipped in 256.93s`.
  Clean archive candidate `afa57d0` rebuilt wheel/sdist `1.1.3`, both Twine
  checks passed, and the sdist contains `513` entries. No publication was
  performed; dependency governance remains an open release veto.
- **Local observability sampling and latency/backpressure metrics**: configure
  stable bounded span sampling with `SpanRecorder(sample_rate=...)`; local
  metrics now include completed span latency/status counters plus accepted event
  publishes, subscriber/exporter failures, and coarse publish latency. The
  contract remains integer-only, dependency-free, and non-failing; percentile
  histograms, durable/remote export, and hosted trace search remain deferred.
  Focused validation reports `32 passed in 0.27s`; the tracked application
  regression reports `1265 passed, 1 skipped in 203.80s`. Black, Ruff,
  changed-boundary mypy, compile, doctor, and security review pass. A clean
  committed-HEAD archive package audit at `025b6a7` rebuilt wheel/sdist `1.1.3` with build
  and Twine exit 0; the sdist contains `510` entries, all 5 required
  public-file checks pass, and the workspace-only audit is empty. No
  publication was performed.
- **Bounded local observability retention metrics**: `EventStream.metrics()`
  and `SpanRecorder.metrics()` now expose retained capacity, eviction counts,
  subscriber count, and open-span count as thread-safe integer snapshots.
  Sampling, histograms, remote aggregation, and exporter delivery remain
  deferred. Focused validation reports `30 passed in 0.25s`; the exact tracked
  manifest reports `1263 passed, 1 skipped in 248.55s` across 108 tracked test
  files. Black, Ruff, changed-boundary mypy, compile, diff, and network-free
  doctor pass. A clean committed-candidate package audit rebuilt wheel/sdist
  `1.1.3` with build and Twine exit 0; the sdist contains `507` entries, all 5
  required public-file checks pass, and the workspace-only audit is empty. No
  publication was performed.
- **Bounded local tool spans**: normal sync and async ReAct tool executions
  now record optional `agent.tool` child spans under their open model-step
  span. Only bounded tool identity, step, error status, and result length are
  retained; approval replay and hosted/remote export remain separate
  boundaries. Focused validation reports `38 passed in 0.34s`; the exact
  tracked manifest reports `1263 passed, 1 skipped in 263.89s` across 108
  tracked test files. Black, Ruff, changed-boundary mypy, compile, diff, and
  network-free doctor pass. A clean committed-candidate package audit rebuilt
  wheel/sdist `1.1.3` with build and Twine exit 0; the sdist contains `504`
  entries, all 5 required public-file checks pass, and the workspace-only audit
  is empty. No publication was performed.
- **Bounded local trace spans**: added thread-safe `TraceSpan` and
  `SpanRecorder` contracts with bounded retention, redacted flat attributes,
  parent/trace validation, terminal status transitions, and JSON inspection.
  Optional agent wiring links model-step spans to `model.chunk`,
  `model.response`, and `DecisionTrace` IDs for sync and async ReAct runs.
  Tool spans, hosted/remote exporters, sampling, and backpressure remain
  outside this local contract. Focused validation reports `36 passed in
  0.43s`; the exact tracked manifest reports `1261 passed, 1 skipped in
  260.28s` across 108 tracked test files. Black, Ruff, changed-boundary
  mypy, compile, diff, and network-free doctor pass. The direct public span
  constructor also enforces the serialized attribute byte bound. Package
  candidate `fc39e9a` rebuilt wheel/sdist `1.1.3` with build and Twine exit 0;
  the sdist contains `501` entries, all 5 required public-file checks pass,
  and the workspace-only audit is empty. No publication was performed.
- **Bounded provider stream aggregation and agent chunk events**: added
  `LLMProvider.complete_from_stream` to reconstruct streamed text, fragmented
  JSON tool calls, usage trailers, finish reasons, and safe request IDs into a
  normal `LLMResponse`, including ID-safe multi-tool assembly. Opt-in
  `AutonomousConfig(stream_model_events=True)` now emits metadata-only
  `model.chunk` events for sync and async ReAct steps; default completion
  behavior is unchanged. Raw content, arguments, provider SDK objects, remote
  transport, trace/span export, backpressure, and hard cancellation remain
  outside this bounded local contract. Focused validation reports `54 passed
  in 0.61s`; the exact tracked manifest reports `1253 passed, 1 skipped in
  260.34s` across 108 tracked test files. Black, Ruff, changed-boundary mypy,
  compile, diff, and network-free doctor pass; doctor reports `ready=true`,
  all eight checks true, and network false. A clean committed-HEAD ZIP archive
  rebuilt wheel/sdist `1.1.3`; build and Twine exited 0, the sdist contains 498
  entries including ADR-050 and the QA/review artifacts, and the workspace-only
  audit is empty. No publication was performed.
- **Durable local handoff identity and ownership**: added bounded
  `HandoffRecord`/`HandoffStore` contracts with thread-safe in-memory and
  atomic file-backed stores, SHA-256 task/context digests instead of raw task
  persistence, explicit `pending → accepted → completed/failed` ownership
  transitions, fencing leases, and optional sync/async `create_handoff_tool`
  integration. Remote routing, scheduling, notifications, hard cancellation,
  and exactly-once side effects remain outside the contract. Focused handoff
  and store coverage reports `30 passed in 0.31s`; the exact tracked manifest
  reports `1248 passed, 1 skipped in 238.37s` across 108 tracked test files.
  Black, Ruff, changed-boundary mypy, compile, diff, and network-free doctor
  pass. A clean committed-HEAD archive rebuilt wheel/sdist `1.1.3`; build and
  Twine exited 0, the sdist contains 495 entries including ADR-049, and the
  workspace-only audit is empty. No publication was performed.
- **Versioned evaluation fixtures and optional judge contract**: `EvalCase`
  now carries a bounded `fixture_version` and trajectory quota, while
  `EvaluationHarness.run` accepts an optional provider-neutral host judge with
  bounded score/decision/rationale results, redacted observations, and typed
  fail-closed errors. Deterministic evaluation remains the baseline; provider
  orchestration, calibration, async judges, and semantic-faithfulness claims
  remain outside this contract. Focused evaluation coverage reports `20 passed
  in 0.24s`; the exact tracked manifest reports `1242 passed, 1 skipped in
  242.17s` across 107 tracked test files. Black, Ruff, changed-boundary mypy,
  compile, diff, and network-free doctor pass. A clean committed-HEAD archive
  rebuilt wheel/sdist `1.1.3`; build and Twine exited 0, the sdist contains 492
  entries including ADR-048, and the workspace-only audit is empty. No
  publication was performed.
- **Provider correlation in agent observability**: bounded provider request IDs
  now flow from `LLMResponse` into sync/async `model.response` lifecycle events
  and `DecisionTrace` JSON export, with malformed IDs omitted. No raw provider
  objects are copied. Focused correlation coverage reports `73 passed in
  1.45s`; the exact tracked manifest reports `1237 passed, 1 skipped in
  249.77s` across 107 tracked test files. Black, Ruff, changed-boundary mypy,
  compile, diff, and network-free doctor pass. A clean committed-HEAD archive
  rebuilt wheel/sdist `1.1.3`; build and Twine exited 0, the sdist contains 491
  entries with ADR-047 and the Slice 101 files, and the workspace-only audit is
  empty. Incremental chunk aggregation, a full trace/span graph, durable/remote
  exporters, and hard cancellation remain separate boundaries. No publication
  was performed.
- **Bounded stream usage and exporter seams**: native OpenAI-compatible and
  Anthropic streams now expose bounded final `TokenUsage` trailers and provider
  request IDs when available; OpenAI usage requests are opt-in and Anthropic
  partial usage is merged. `EventStream` accepts a host-owned exporter that
  receives only redacted events, validates its contract, and isolates exporter
  failures from runs. Focused provider/event coverage reports `16 passed in
  0.28s`; the exact tracked manifest reports `1237 passed, 1 skipped in
  253.10s` across 107 tracked test files. Black, Ruff, changed-boundary mypy,
  compile, diff, and network-free doctor pass. A clean committed-HEAD archive
  rebuilt wheel/sdist `1.1.3`; build and Twine exited 0, the sdist contains 490
  entries with ADR-046 and the Slice 100 files, and the workspace-only audit is
  empty. Automatic provider-to-agent trace linkage, durable/remote exporters,
  and hard cancellation remain separate boundaries. No publication was
  performed.
- **Async-capable tools and handoffs**: added optional awaitable tool handlers,
  async registry execution, and async agent-loop dispatch. Existing synchronous
  tools remain compatible through executor-backed fallback; configured trusted
  execution policies take precedence so async dispatch cannot bypass their
  bounds. Approval, bounded validation, guardrails, and structured error
  handling remain shared. Handoffs use explicitly declared async target/context
  methods when available, while durable handoff identity, ownership transfer,
  remote routing, and hard cancellation remain separate boundaries. Focused
  coverage reports `68 passed in 0.46s`; the exact tracked manifest reports
  `1235 passed, 1 skipped in 215.23s` across 107 tracked test files. Black,
  Ruff, changed-boundary mypy, compile, diff, and network-free doctor pass. A
  clean committed-HEAD archive rebuilt wheel/sdist `1.1.3`; build and Twine
  exited 0, the sdist contains 489 entries with all five slice files, and the
  workspace-only audit is empty. No publication was performed.
- **Editable durable tool approvals**: approved decisions may persist one
  bounded JSON `edited_arguments` object through the in-memory or atomic file
  approval store. Sync and async durable resume execute the persisted edit after
  one-time claim; invalid or denied-with-edit decisions fail closed without
  mutating the pending request. Arbitrary multi-turn request/response HITL and
  cross-process leases remain separate follow-on boundaries.
- **Editable-approval validation**: the focused approval/run/agent slice reports
  `44 passed in 0.46s`; the exact tracked application manifest reports `1197
  passed, 1 skipped in 204.41s`; Ruff, Black, mypy, compile, diff, and doctor
  pass. A clean current archive rebuilt `1.1.3`; Twine passed, the sdist has
  470 entries including ADR-034, and the workspace-only audit is empty.
- **Durable human input**: added bounded in-memory/file request records and the
  `request_human_input` tool. Durable sync/async ReAct runs persist a pending
  input cursor, validate one host response against a JSON-Schema subset, or
  resume with a typed rejection; cross-process leases, notifications, and
  multi-round conversations remain explicit follow-on boundaries.
- **Durable human-input validation**: the focused interaction/run/tool/agent
  slice reports `61 passed in 0.51s`; the exact tracked application manifest
  reports `1202 passed, 1 skipped in 211.16s`; Ruff, Black, mypy, compile, diff,
  and doctor pass. A clean current archive rebuilt wheel/sdist `1.1.3`; Twine
  passed for both; the sdist contains 473 entries, includes ADR-035, and the
  workspace-only audit found zero preserved Doctrine files.
- **Cross-process fencing leases**: added `FileLeaseManager` with bounded
  caller-owned JSON state, OS-level inter-process locking, atomic replacement,
  restart-safe fencing counters, expiry, renew/release, and fail-closed typed
  storage errors. The focused resource/lease slice reports `41 passed in
  3.64s`; the exact tracked manifest reports `1207 passed, 1 skipped in
  214.53s`; Ruff, Black, changed-boundary mypy, compile, and doctor pass. A
  clean archive rebuilt wheel/sdist `1.1.3`; Twine passed for both, the sdist
  contains 475 entries including ADR-035 and ADR-036, and the workspace-only
  audit found zero preserved Doctrine files. Durable-store integration, remote
  authentication, and exactly-once effects remain outside this slice.
- **Approval-store ownership**: `FileApprovalStore` now acquires a namespaced
  per-record fencing lease before file-backed get/create/decide/consume/list
  operations. Acquisition failures return `APPROVAL_LEASE_ERROR` without
  mutation; release failures return `APPROVAL_LEASE_RELEASE_ERROR` with
  uncertain-commit guidance. Focused approval/lease coverage reports `8 passed
  in 0.31s`; the exact tracked manifest reports `1209 passed, 1 skipped in
  199.58s`; Ruff, Black, changed-boundary mypy, compile, diff, and doctor pass.
  A clean archive rebuilt wheel/sdist `1.1.3`; Twine passed for both, the sdist
  contains 477 entries including ADR-037, and the workspace-only audit found
  zero preserved Doctrine files. Input/run store integration and host
  notifications remain outside this slice.
- **Human-input store ownership**: extracted the shared `DurableRecordLease`
  wrapper and applied it to `FileHumanInputStore` for per-record
  get/create/respond/reject/consume/list fencing. Acquisition failures return
  `HUMAN_INPUT_LEASE_ERROR` without mutation; release uncertainty is typed.
  Focused approval/input/lease coverage reports `13 passed in 0.48s`; the exact
  tracked manifest reports `1211 passed, 1 skipped in 219.68s`; Ruff, Black,
  changed-boundary mypy, compile, diff, and doctor pass. A clean archive
  rebuilt wheel/sdist `1.1.3`; Twine passed for both, the sdist contains 480
  entries including ADR-038, and the workspace-only audit found zero preserved
  Doctrine files. Run-store ownership, notifications, authentication, and
  multi-round interaction remain outside this slice.
- **Run-store ownership**: `FileAgentRunStore` now acquires a namespaced
  per-run fencing lease for load and the complete compare-and-set save
  operation. Acquisition failures return `RUN_CHECKPOINT_LEASE_ERROR` without
  reading or mutating the checkpoint; release uncertainty is typed. Focused
  run-store coverage reports `14 passed in 2.66s`; the exact tracked manifest
  reports `1213 passed, 1 skipped in 228.60s`; Ruff, Black, changed-boundary
  mypy, compile, diff, and doctor pass. A clean archive rebuilt wheel/sdist
  `1.1.3`; Twine passed for both, the sdist contains 482 entries including
  ADR-039, and the workspace-only audit found zero preserved Doctrine files.
  Host notifications, authentication, exactly-once effects, and multi-round
  interaction remain outside this slice.
- **Human-input host hooks**: added local `HumanInputNotifier` and
  `HumanInputAuthorizer` protocols to both human-input stores. Lifecycle
  notifications for created/responded/rejected omit response payloads;
  actor authorization runs inside the record lease and fails closed. Legacy
  no-actor callers remain compatible, while notification failures are typed
  after persistence so the durable record remains authoritative. Focused
  host/interaction/run coverage reports `49 passed in 2.80s`; the exact
  tracked manifest reports `1215 passed, 1 skipped in 227.81s`; Ruff, Black,
  changed-boundary mypy, compile, diff, and doctor pass. A clean archive
  rebuilt wheel/sdist `1.1.3`; Twine passed for both, the sdist contains 484
  entries including ADR-040 and the host-hook regression, and the
  workspace-only audit found zero preserved Doctrine files. Remote
  authentication/transport, exactly-once effects, and multi-round interaction
  remain separate follow-on boundaries.
- **Bounded multi-round human input**: durable human-input requests now support
  an explicit `max_rounds` quota, same-record `continue_round`, and immutable
  completed-round history in memory and atomic file stores. Continuation stays
  behind the per-record lease, authorization covers the `continue` action,
  notifications remain metadata-only, and durable runs can wait on the same
  interaction before resume. The agent preserves prior responses for the
  multi-round tool result while keeping the one-shot result shape compatible.
  Focused coverage reports `23 passed in 2.74s`; the exact tracked manifest
  reports `1219 passed, 1 skipped in 215.53s`; Ruff, Black, compile, diff,
  doctor, and changed-boundary mypy pass. A clean archive rebuilt wheel/sdist
  `1.1.3`; Twine passed for both, the sdist contains 485 entries including
  ADR-041, the interactions module, and the run regression, and the
  workspace-only audit found zero preserved Doctrine files. No publication was
  performed.
- **Bounded per-node workflow retry**: added `RetryPolicy` with capped
  exponential backoff, persisted retry counts/timestamps, retry context
  metadata, and typed `NODE_RETRY_EXHAUSTED` failures for ordinary workflow
  nodes. Existing workflows without a policy still fail immediately; parallel
  branch retry remains a separate boundary. Focused workflow/replay coverage
  reports `22 passed in 4.20s`; the exact tracked manifest reports `1222
  passed, 1 skipped in 222.42s`; Ruff, Black, compile, diff, doctor, and
  changed-boundary mypy pass. A clean archive rebuilt wheel/sdist `1.1.3`;
  Twine passed for both, the sdist contains 486 entries including ADR-042, the
  workflow module, and its regression, and the workspace-only audit found zero
  preserved Doctrine files. No publication was performed.
- **Durable event cursors and cancellation**: added JSON-safe `EventCursor` and
  `EventBatch` values, bounded cursor reads, explicit `EVENT_CURSOR_EXPIRED`
  errors when ring retention has evicted a cursor, and cooperative cancellation
  support for event waiters using MAPLE's existing token contract. Remote
  transport, provider-native token linkage, and hosted exporters remain
  separate boundaries. Focused event/lifecycle coverage reports `37 passed in
  2.28s`; the exact tracked manifest reports `1226 passed, 1 skipped in
  216.99s`; Ruff, Black, compile, diff, doctor, and changed-boundary mypy
  pass. A clean committed-HEAD archive rebuilt wheel/sdist `1.1.3`; build and
  Twine exited 0, the sdist contains 487 entries including all three slice
  files, and the workspace-only audit found zero preserved Doctrine files. No
  publication was performed.
- **Bounded context-aware handoffs**: added an explicit `allowed_context_keys`
  allowlist, recursive JSON bounds and copy-on-boundary behavior, typed denied
  key/unsupported-target failures, and `AutonomousAgent` context-aware goal
  entry points whose initial context is retained in local run checkpoints.
  Legacy no-context handoffs remain compatible; async target execution, durable
  handoff identity, ownership transfer, and remote routing remain separate.
  Focused handoff/agent coverage reports `50 passed in 4.40s`; the exact tracked
  manifest reports `1230 passed, 1 skipped in 227.55s`; Ruff, Black, compile,
  diff, doctor, and changed-boundary mypy pass. A clean committed-HEAD archive
  rebuilt wheel/sdist `1.1.3`; build and Twine exited 0, the sdist contains 488
  entries including all three slice files, and the workspace-only audit found
  zero preserved Doctrine files. No publication was performed.
- **Agent-framework parity ledger**: added a source-backed functionality and
  runtime matrix for LangGraph, CrewAI, Microsoft Agent Framework, LlamaIndex,
  and OpenAI Agents SDK. It separates MAPLE's native infrastructure strengths
  from partial/deferred runtime surfaces and records the next highest-value
  gaps without counting adapters as parity.
- **Durable synchronous agent runs**: added bounded in-memory and atomic file
  `AgentRunStore` implementations with versioned JSON-safe ReAct checkpoints.
  Synchronous goals can pause on durable approval and resume after restart
  without repeating a completed tool call; the async path is extended in the
  following entry.
- **Async durable agent runs**: `pursue_goal_async(..., run_id=...)` now writes
  the same bounded checkpoints through executor-backed local store operations,
  and `resume_run_async()` recovers interrupted or approval-paused runs. Durable
  async tool calls pause before later side effects; distributed leases,
  exactly-once effects, and sandboxing remain outside the contract.
- **Async durable-run validation**: the tracked application suite reports
  `1,194 passed, 1 skipped in 205.06s`; the focused async/store slice reports
  `9 passed in 0.30s`; and a clean archive rebuilt the `1.1.3` wheel/sdist with
  both Twine checks passing and zero preserved workspace-only files.
- **Unified agent-run lifecycle events**: `AutonomousAgent.set_event_stream()`
  now exposes shared sync/async started, resumed, model, tool, pause, complete,
  and bounded failure metadata with usage trailers. Prompts, tool arguments,
  outputs, and final results are not emitted; ring eviction remains visible via
  `EventStream.dropped_count`.
- **Lifecycle-event gate status**: the focused slice reports `10 passed in
  0.27s`; static, doctor, clean-artifact, and Twine checks pass. The latest
  exact tracked run remains conditional after one existing Windows loopback
  oversized-body `ConnectionAbortedError` (`1194 passed, 1 failed, 1 skipped`);
  the isolated test passes and no retry-until-lucky result is claimed.
- **Loopback response hardening**: bounded JSON responses now explicitly flush
  and close their HTTP connection, eliminating the Windows oversized-body
  response race without changing routes or payloads. The server suite reports
  `4 passed in 2.34s`, and the exact tracked suite reports `1,195 passed, 1
  skipped in 222.53s` with no warning output.
- **Final artifact boundary**: the current clean `git archive HEAD` snapshot
  builds wheel/sdist `1.1.3`; both Twine checks pass, the 469-entry sdist
  contains ADR-031/032/033 and the durable/event modules, and the workspace-only
  audit is empty. Doctor reports `ready: true`; nothing was published.
- **Post-slice release revalidation**: the 101 tracked Python test files now
  report `1,191 passed, 1 skipped in 217.81s` with no warning output. A clean
  archive rebuilt wheel/sdist `1.1.3`; both Twine checks passed, the 466-entry
  sdist includes the durable-run module, and network-free doctor readiness is
  true. Workspace-only Doctrine and fresh-review gates remain open.
- **Tracked release-suite revalidation**: the 100 tracked test files now report
  `1,185 passed, 1 skipped in 210.07s` with no warning output; the slow
  workspace-only Doctrine gold verifier remains separately documented as open.
- **Clean tracked release artifacts**: a `git archive HEAD` snapshot built the
  wheel and sdist successfully; both Twine checks passed, and a 460-file sdist
  contained none of the preserved workspace-only files.
- **Explicit release boundaries**: documented the fail-closed status of the
  Redis, mutual-TLS, OAuth2, and untrusted-code execution compatibility
  surfaces and added regression assertions so unsupported functionality is not
  presented as implemented.
- **Bounded agent handoff tools**: `create_handoff_tool` exposes a specialist's
  synchronous `pursue_goal` boundary as an approval-by-default model tool with
  an 8,192-character task limit, structured goal results, and redacted target
  failure errors. The local primitive does not claim durable or distributed
  routing.
- **Deadline-bounded async orchestration**: async supervised and consensus
  execution now accepts a total `timeout_seconds` budget and a cooperative
  `CancellationToken`. Native async child tasks are canceled and drained, while
  sync-only executor fallbacks are documented as unable to be forcibly stopped;
  interruption returns typed `ORCHESTRATION_TIMEOUT` or
  `ORCHESTRATION_CANCELLED` errors.
- **Bounded structured-output repair**: `AutonomousConfig.max_output_retries`
  optionally allows up to three correction attempts for invalid typed/schema
  output or output-guardrail rejection. Retries consume normal reasoning and
  token budgets, preserve structured errors on exhaustion, and default to
  fail-fast behavior.
- **Bounded multi-agent orchestration**: supervisor and consensus execution now
  fan out independent goals with a configurable `max_parallel_agents` limit,
  deterministic result ordering, sync/async entry points, and normalized worker
  exceptions. No distributed scheduler or new dependency is claimed.
- **Per-goal token accounting and hard budgets**: autonomous goals now expose
  aggregate provider token usage through `Goal.token_usage`, with optional
  `AutonomousConfig.max_total_tokens` enforcement across sync/async reasoning
  and reflection. Missing or malformed usage and budget overruns fail closed
  before tool side effects; no new dependency was added.
- **Optional bounded Protobuf serialization**: implemented both directions of
  `SerializationFormat.PROTOBUF` using an optional `google.protobuf.Struct`
  envelope. MAPLE preserves its existing JSON-compatible special-value handling,
  caps inbound and outbound payloads at 1 MiB, rejects malformed envelopes, and
  returns `PROTOBUF_UNAVAILABLE` when protobuf is absent. Core/autonomy coverage
  reports `240 passed in 3.37s`; no dependency was added.
- **Typed tool contracts**: added optional Pydantic-style `Tool.input_model`
  and `Tool.output_model` boundaries. MAPLE now publishes model-derived tool
  schemas, validates inputs before handler execution, normalizes validated
  fields for handlers, and returns validated output model instances. Focused
  contract/tool/agent coverage reports `43 passed in 0.37s`; the full autonomy
  surface reports `212 passed in 3.26s`; no new dependency was added.
- **Typed model outputs**: added additive Pydantic-style `output_model` support
  to `AutonomousConfig`. MAPLE now advertises the model JSON Schema, parses
  bounded JSON, returns a validated model instance, supports Pydantic v1/v2
  method names, and fails closed on invalid model output. The autonomy suite
  reports `210 passed in 3.37s`; no new dependency was added.
- **Repository-wide Ruff closure**: cleaned the final legacy import-boundary
  findings in the Doctrine adapter and security authentication/separation
  modules with narrow E402 handling and preserved optional JWT behavior. The
  affected regression reports `107 passed in 4.02s`; Ruff, Black, isort, mypy,
  and compile checks pass, and broad `ruff check maple` reports zero findings.
  The exact-current full repository suite remains an open release gate.
- **Residual module-header lint closure**: converted secondary module headers
  across autonomy, broker, LLM, monitoring, security, and state package
  surfaces to comments. The affected suite reports `635 passed, 1 skipped`;
  changed-file quality/type checks pass. Broad `ruff check maple` decreased
  from `58` diagnostics to `19` (`E402 19`, `F401 0`). The exact-current full
  repository suite remains an open release gate.
- **Verified unused-import closure**: removed imports proven unused by Ruff
  across 13 runtime files, preserved the S2 optional SDK compatibility probe
  with a narrow line-level exception, and closed two secondary module headers.
  The affected suite reports `777 passed, 1 skipped`; current S2/resource/link
  revalidation reports `130 passed`. Broad `ruff check maple` decreased from
  `95` diagnostics to `58` (`E402 58`) with zero F401 findings. Remaining E402
  debt remains a release gate.
- **Legacy header/import lint closure**: converted secondary module headers to
  comments and removed verified unused imports across seven runtime files. The
  affected regression reports `628 passed, 1 skipped in 16.35s`; changed-file
  Ruff, Black, isort, mypy, and compile checks pass. Broad `ruff check maple`
  decreased from `171` diagnostics to `95` (`E402 69`, `F401 26`). Remaining
  legacy lint remains a release gate.
- **Safe legacy lint and FIPA closure**: removed verified unused imports and
  locals, redundant formatting, and secondary module-header lint debt across
  seven runtime files; corrected FIPA ACL translation to emit the mapped
  performative and added regression coverage. The affected regression reports
  `131 passed in 48.43s`; changed-file Ruff, Black, isort, and mypy checks pass.
  Broad `ruff check maple` decreased from `250` diagnostics to `171`
  (`E402 140`, `F401 31`). Remaining legacy lint remains a release gate.
- **Release preflight refresh**: the explicit Python 3.10-target mypy audit is
  clean across all 93 source files; the focused cross-surface regression is
  `269 passed, 1 skipped`, the full LLM suite is `36 passed`, and wheel/sdist,
  Twine, formatter, enforced Ruff, compile, and network-free doctor gates pass.
  Full repository regression, broad legacy `maple/` Ruff debt,
  dependency/security audit disposition, and fresh verification remain release
  gates; no publication or website change was performed.
- **Mypy toolchain contract**: retained the package's Python `>=3.8` runtime
  support while setting the static-analysis target to Python 3.10, the minimum
  accepted by mypy 2.x. Default mypy now reports no issues across 93 source
  files, and the wider cross-surface regression is `616 passed, 1 skipped`.
- **Security boundary hardening**: added a bounded A2A registry timeout,
  explicit MCP URL-boundary regressions, and a size-bounded restricted pickle
  unpickler that rejects callable/module globals. The security regression is
  `37 passed`; isolated `pip check` and `pip-audit` are clean, and Bandit
  `-ll` reports zero medium/high findings. Thirty-five low-severity legacy
  findings remain explicitly tracked; no publication or website change was
  performed.
- **OpenAI SDK resource-function boundary**: implemented the previously
  undefined `maple_resource_request` route with injected `ResourceManager`
  allocation, finite-positive input validation, and fail-closed behavior when
  no resource service is configured. The offline adapter regression passes 2
  tests, changed-file mypy/Ruff are clean, and the aggregate audit is now
  `51 errors` in 4 files.
- **LangGraph recovery boundary**: implemented bounded retry,
  resource-reallocation, and graceful-degradation decisions for the adapter's
  existing error route, and made optional LangGraph/LangChain imports type-safe
  across the unavailable-SDK fallback. The offline recovery regression passes
  3 tests, changed-file checks are clean, and the aggregate audit is now
  `42 errors` in 3 files.
- **CrewAI tool-boundary closure**: implemented the advertised MAPLE
  communication, resource, secure-link, and priority tools, with structured
  failures for unavailable services and a type-safe optional CrewAI fallback.
  The offline adapter regression passes 3 tests, changed-file checks are clean,
  and the aggregate audit is now `27 errors` in 1 file.
- **NATS optional-transport type closure**: typed nullable NATS configuration,
  optional SDK/error aliases, message-ID/result boundaries, callback payloads,
  and the synchronous event-loop wrapper without attempting network access.
  The offline NATS checks report `1 passed, 1 skipped` because `nats-py` is not
  installed, and the explicit Python 3.10-target audit is clean across all 93
  source files.
- **LLM provider SDK type boundaries**: clarified optional OpenAI and Anthropic
  client configuration, compatible request payload containers, and response
  parsing boundaries without changing provider behavior. The native provider
  streaming regression passes 3 tests, changed-file mypy is clean with skipped
  imports, and the aggregate audit is now `62 errors` in 5 files.
- **Foundational runtime type-boundary cleanup**: narrowed `Result` unions,
  message/ID builders, autonomy tools and workflows, MCP discovery, state
  storage, security/audit/authentication, core-agent queues, task scheduling,
  and health-monitoring state without weakening runtime behavior. Focused
  regressions and changed-surface quality checks are recorded in the slice 29
  review/QA artifacts. The aggregate type audit is still open at `313 errors`
  in 46 files, and the installed mypy target mismatch remains a release gate.
- **Broker/MCP release boundaries**: typed broker singleton, queue, routing,
  and production-factory state; added explicit MCP adapter boundaries and a
  fail-closed result for unconfigured resource management instead of an
  attribute error. Broker and MCP regressions are recorded in the slice 30
  evidence; aggregate type debt remains open at `287 errors` in 44 files.
- **Resource primitive typing**: clarified resource specification serialization,
  manager initialization, and negotiation request/offer queues without changing
  allocation behavior. The resource package passes 92 tests; aggregate type
  debt remains open at `277 errors` in 43 files.
- **Fresh release-gate revalidation**: the current tree builds the 1.1.3
  wheel/sdist, both artifacts pass Twine validation, the network-free doctor
  reports `ready: true`, and the full Maple formatter plus tools/tests lint and
  compile checks pass. No external publish was performed.
- **MCP resource-management integration**: `MCPAdapter` now accepts optional,
  host-owned `ResourceManager` and `ResourceNegotiator` services. Validated
  `allocate`, `release`, and `negotiate` actions return structured results;
  missing services remain fail-closed. The focused MCP/resource suite passes
  97 tests, and the explicit Python 3.10-target aggregate type audit is now
  `266 errors` in 40 files. See ADR-023 and the slice 33 review/QA evidence.
- **Task monitoring type boundary**: completed public Optional and return
  annotations in `TaskMonitor` without changing monitoring behavior. The
  monitoring/task-management regression surface passes 156 tests, and the
  aggregate explicit Python 3.10-target audit is now `252 errors` in 39 files.
- **Task scheduler type boundary**: completed scheduler policy, metrics,
  lifecycle, callback, and queued-task narrowing without changing scheduling
  behavior. The scheduler regression surface passes 27 tests, and the
  aggregate explicit Python 3.10-target audit is now `246 errors` in 38 files.
- **Performance optimizer type boundary**: completed optimizer lifecycle,
  callback, cache-signature, trend, and loop contracts without changing
  optimization behavior. The performance-optimizer regression surface passes
  37 tests, and the aggregate explicit Python 3.10-target audit is now
  `239 errors` in 37 files.
- **Fault-tolerance boundary**: completed circuit-breaker, executor lifecycle,
  retry, recovery-handler, and callback contracts. Also fixed the executor's
  half-open circuit transition to use a writable validated state boundary;
  fault-tolerance tests pass 10, and the aggregate audit is now `221 errors`
  in 36 files.
- **Result-collector type boundary**: completed collector lifecycle, metadata,
  timeout, callback, filtering, cleanup, and background-loop contracts. Custom
  aggregation now fails with structured data when its callable is absent; the
  result-collector suite passes 33 tests, and the aggregate audit is now
  `205 errors` in 35 files.
- **CLI/package validation type boundary**: annotated the local doctor CLI,
  package validation, and banner contracts without changing their behavior.
  CLI/basic regressions pass 8 tests, the explicit changed-file mypy check is
  clean, and the aggregate audit is now `201 errors` in 33 files.
- **Serialization/provider registry type boundary**: annotated optional
  serialization dependency checks, message serialization input, and built-in
  provider registration lifecycle without changing runtime behavior. The
  serialization/provider suite passes 32 tests, the explicit changed-file
  mypy check is clean, and the aggregate audit is now `198 errors` in 31 files.
- **Error/state lifecycle type boundary**: annotated consistency and
  synchronization manager constructor contracts without changing distributed
  state behavior. The state regression surface passes 22 tests, the explicit
  changed-file mypy check is clean, and the aggregate audit is now
  `196 errors` in 30 files.
- **Failure-detection type boundary**: completed circuit-breaker wrapper,
  detector lifecycle, recovery, callback, and background-loop contracts while
  preserving failure detection behavior. The dedicated discovery regression
  passes 14 tests, the explicit changed-file mypy check is clean, and the
  aggregate audit is now `181 errors` in 29 files.
- **Discovery registry/capability boundary**: clarified optional registry
  filters and registration inputs, capability requirement parameters, matcher
  lifecycle, and compatibility-matrix construction without changing discovery
  behavior. The combined registry/capability/health regression passes 43 tests,
  the explicit changed-file mypy checks are clean, and the aggregate audit is
  now `172 errors` in 27 files.
- **Security link/encryption type boundary**: clarified optional link IDs and
  lifecycle state, encryption metadata, crypto-manager narrowing, and signing
  key inputs without changing cryptographic behavior. The link/encryption
  regressions pass 34 tests, both explicit changed-file mypy checks are clean,
  and the aggregate audit is now `163 errors` in 25 files.
- **Communication pattern type boundary**: clarified agent and stream
  constructors, typed pending request state, narrowed broker result boundaries,
  and normalized direct publish IDs and stream subscribers to their declared
  contracts. The communication regression surface passes 49 tests, all three
  changed-file mypy checks are clean, and the aggregate audit is now
  `152 errors` in 22 files.
- **Agent handler type boundary**: clarified message-handler construction,
  registry storage and lookup, handler predicates, and list results without
  changing dispatch behavior. The agent regression surface passes 33 tests,
  the changed-file mypy check is clean, and the aggregate audit is now
  `150 errors` in 21 files.
- **Error recovery result boundary**: narrowed retry fallback and circuit-breaker
  error values to their generic `Result` contracts using static-only casts;
  runtime error payloads and failure transitions are unchanged. The error suite
  passes 42 tests, both changed-file mypy checks are clean, and the aggregate
  audit is now `147 errors` in 19 files.
- **State synchronization result boundary**: separated the set and delete
  operation results in the synchronizer so their concrete state-store result
  types do not collide during static analysis. The synchronization regression
  passes 9 tests, the changed-file mypy check is clean, and the aggregate audit
  is now `146 errors` in 18 files.
- **Autonomy event payload typing**: separated list and mapping containers in
  recursive event redaction so payload shape and secret replacement remain
  explicit under static analysis. The event regression passes 5 tests, the
  changed-file mypy check is clean, and the aggregate audit is now
  `143 errors` in 17 files.
- **Workflow next-node typing**: initialized the execution loop’s next-node
  value with its declared optional contract before sequential or parallel route
  assignment. Workflow and replay regressions pass 19 tests, the changed-file
  mypy check is clean, and the aggregate audit is now `142 errors` in 16 files.
- **Health-monitor type boundary**: clarified status defaults, monitor lifecycle
  returns, optional heartbeat metrics, callback registration, and background
  loop contracts without changing health evaluation behavior. The health
  regression passes 15 tests, the changed-file mypy check is clean, and the
  aggregate audit is now `136 errors` in 15 files.
- **Legacy interop adapter typing**: clarified A2A, ACP, and FIPA ACL adapter
  constructors and the FIPA JSON decode boundary without changing translation
  behavior. No dedicated adapter tests exist; import smoke, compile, formatter,
  and changed-file mypy checks pass, and the aggregate audit is now
  `132 errors` in 12 files.
- **Production broker factory typing**: separated concrete in-memory, NATS, and
  S2 broker locals so optional backend implementations do not collide during
  static analysis. The S2/broker regression passes 16 tests, the changed-file
  mypy check is clean, and the aggregate audit is now `130 errors` in 11 files.
- **AutoGen adapter typing**: clarified adapter construction, agent registry,
  group-chat inputs, and mixed integer/float performance metrics without
  changing AutoGen translation or send behavior. Import smoke reports
  `AUTOGEN_AVAILABLE: True`, the changed-file mypy check is clean, and the
  aggregate audit is now `126 errors` in 10 files.
- **Doctrine adapter result boundaries**: narrowed artifact-reference values,
  validation error propagation, and agent send results without changing
  fail-closed schema validation or routability behavior. The doctrine adapter
  suite passes 34 tests, the changed-file mypy check is clean, and the aggregate
  audit is now `119 errors` in 9 files.
- **Security compatibility façade typing**: typed intentional authentication,
  authorization, and link fallbacks, including token/link state and result
  contracts, without changing fallback behavior. The security-init regression
  passes 30 tests, the changed-file mypy check is clean, and the aggregate audit
  is now `95 errors` in 8 files.
- **S2 stream adapter typing**: clarified stream helper/read-session contracts
  and narrowed optional basin/stream SDK boundaries without changing dependency
  fallback behavior. The mocked S2 adapter suite passes 16 tests, the
  changed-file mypy check is clean, and the aggregate audit is now
  `87 errors` in 7 files.
- **Repository formatter gate closure**: normalized the tracked `maple/`
  source tree with the configured Black and isort profiles. Both checks are
  now idempotent, the focused runtime gate remains `240 passed`, and a fresh
  wheel/sdist build passes Twine validation. Full-repository regression is
  still incomplete, and type/security debt remains explicitly open.
- **Fail-closed CI quality and security gates**: removed silent success paths
  from the CI, quality, dependency-audit, and security workflows; security
  reports are still collected before the original audit status is returned.
  Read-only contents permissions now protect workflows that do not publish or
  mutate repository state. Existing Black/isort/mypy/Bandit debt is therefore
  visible as a release blocker instead of being masked.
- **Repository lint gate closure**: cleared the 154 repository Ruff findings
  across the tracked test surface without weakening import-smoke coverage;
  `python -m ruff check tools tests` now passes, with a 621-test changed
  surface regression and the focused MAPLE gate still green.
- **Legacy test warning closure**: basic-functionality checks now fail closed
  under pytest while preserving their standalone runner, and S2 cache tests
  use `asyncio.run` instead of deprecated event-loop lookup.
- **CI/release preflight**: GitHub Actions now enforces isolated dependency
  consistency, compilation, the network-free doctor, changed-runtime Flake8,
  focused regressions, and built-wheel verification before package release.
- **Live MCP discovery** (`maple.adapters.mcp_adapter`,
  `maple.autonomy.mcp_tools`): added a dependency-free bounded Streamable HTTP
  transport with lazy MCP initialization, JSON/SSE response parsing, live
  paginated `tools/list`, real JSON-RPC `tools/call`, RPC error mapping, and
  strict external descriptor conversion. Live tools require approval by
  default; the historical URL-only discovery call remains offline for
  compatibility.
- **Artifacts and code blocks** (`maple.autonomy.artifacts`): added immutable
  SHA-256-addressed in-memory and file-backed stores with byte quotas, restart
  persistence, hash verification, and a bounded Markdown fence parser that
  returns code as data without executing it. Native sandbox, shell, browser,
  and computer-use execution remain intentionally unimplemented.
- **Provider-agnostic LLM streaming** (`maple.llm.provider`): the shared
  `stream()` contract now yields bounded text chunks, tool-call deltas, and a
  finish event after a successful completion, while preserving typed provider
  errors. Native low-latency provider streams remain explicit overrides.
- **Provider-native LLM streaming** (`maple.llm.openai_provider`,
  `maple.llm.anthropic_provider`): OpenAI-compatible and Anthropic async SDK
  streams now map native text, tool-use/function-call, and finish events into
  the shared bounded contract. Typed request failures and completion-backed
  compatibility fallback remain available when async clients are absent.
- **Bounded async tool fan-out** (`maple.autonomy.agent`): async ReAct turns
  now execute independent tool calls concurrently within the existing
  per-step cap, preserve original tool-call order for the next model turn, and
  isolate worker exceptions as typed tool results.
- **Fail-closed autonomous approval** (`maple.autonomy.agent`): tools marked
  as approval-required now return typed `APPROVAL_REQUIRED`,
  `APPROVAL_ERROR`, or `APPROVAL_DENIED` results without invoking handlers
  unless an approval callback explicitly approves the action.
- **Bounded workflow fan-out/fan-in** (`maple.autonomy.workflow`): independent
  branch nodes can run concurrently with isolated state snapshots, deterministic
  collision-free merging, and a checkpointed join boundary. The trusted
  in-process implementation remains bounded and does not claim sandboxing,
  per-branch retry, or cross-process coordination.
- **Durable tool approvals** (`maple.autonomy.approval`): added bounded
  in-memory and atomic JSON-file approval stores with pending, approved,
  denied, and one-time consumed states. Autonomous agents can persist a
  pending required-tool action, accept a host decision, and claim it before
  execution; full ReAct conversation replay remains separate.
- **Dependency-free vector retrieval** (`maple.autonomy.retrieval`): added a
  bounded in-memory cosine index over caller-supplied finite embeddings, with
  one-vector-per-chunk validation, deterministic ties, source citations, and
  no embedding-model or vector-database dependency.
- **Deterministic retrieval/citation evaluation** (`maple.autonomy.evaluation`):
  added bounded golden source-URI cases with lexical/vector hit support,
  source-level precision/recall/F1 metrics, malformed-runner isolation, and
  explicit separation from generated-answer faithfulness claims.
- **Deterministic grounded-answer evaluation** (`maple.autonomy.evaluation`):
  added bounded source URI/text fixtures, deterministic claim segmentation and
  lexical support ratios, typed threshold/malformed-runner failures, and an
  explicit no-semantic-entailment/no-LLM-judge boundary.
- **Bounded workflow history** (`maple.autonomy.workflow`): added an
  in-process `HistoryCheckpointStore` decorator that retains immutable,
  version-ordered checkpoint snapshots for inspection without claiming
  executable replay or cross-process durability.
- **Bounded conversation sessions** (`maple.autonomy.sessions`): added
  JSON-safe `SessionMessage`/`SessionSnapshot` values plus thread-safe
  in-memory and atomic file-backed stores with quotas, optimistic append/clear
  conflicts, and typed LLM tool-call conversion. Agent binding and replay stay
  explicit follow-on capabilities.
- **Loopback workflow run server** (`maple.autonomy.server`): added a
  dependency-free `WorkflowRegistry` and bounded local HTTP server with
  health, run, resume, and checkpoint inspection routes, stable JSON errors,
  loopback-only binding, and deterministic shutdown.
- **Session-aware agent turns** (`maple.autonomy.agent`): added opt-in sync
  and async binding to bounded session stores, CAS-protected user-turn
  persistence, user/assistant-only replay, and explicit `Goal.session_error`
  reporting when post-execution persistence fails.
- **Bounded workflow execution journal** (`maple.autonomy.replay`,
  `maple.autonomy.workflow`): added deterministic execution keys, bounded
  in-memory and atomic file journals, normalized-output recovery through
  `Workflow.recover`, conflict/malformed-record fail-closed behavior, and
  explicit documentation that this is not an exactly-once side-effect claim.
- **Release metadata hardening**: `pyproject.toml` is now the single source
  for package metadata, the legacy `setup.py` delegates to it, and the source
  manifest includes only files present in the repository. Wheel/sdist builds
  are warning-free and remain Twine-checkable.
- **Native workflow runtime (preview)** (`maple.autonomy.workflow`): validated
  sequential graphs, stable run IDs, JSON-safe node-boundary checkpoints,
  conditional routing, interruption/resume, atomic file persistence, and
  optimistic checkpoint versions. Public API documentation and regression
  tests are included.
- **Typed agent contracts (preview)** (`maple.autonomy.contracts`): bounded
  JSON-Schema validation for tool and model boundaries, structured output
  parsing, and fail-closed input/output guardrails with regression tests.
- **Trusted local execution (preview)** (`maple.autonomy.execution`): bounded
  trusted-handler execution with input/output byte limits, concurrency,
  timeout, cooperative cancellation, approval, and cleanup semantics. The
  public documentation calls out that it is not a hard-kill sandbox.
- **Retrieval/data primitives (preview)** (`maple.autonomy.retrieval`): bounded
  source-bearing documents, deterministic chunking with offsets, and a
  dependency-free lexical retriever with ranked citations and regression tests.
- **Event streaming and redaction (preview)** (`maple.autonomy.events`): bounded
  sequenced event retention, snapshot/wait/subscriber consumers, structured
  payload limits, and recursive credential-key redaction.
- **Evaluation/provider capabilities (preview)** (`maple.autonomy.evaluation`,
  `maple.llm.capabilities`): deterministic output/trajectory evaluation cases,
  redacted bounded reports, declared capability matching, and provider
  initialization fallback.
- **Interop and doctor CLI (preview)** (`maple.autonomy.interop`, `maple.cli`):
  strict versioned JSON adapter envelopes and a network-free machine-readable
  runtime readiness report.

## [1.1.3] - August 2026 - Downstream integration improvements

Hardening and extensibility surfaced by integrating MAPLE into a governed
downstream host. All backward-compatible except two intentional behavior
changes (noted below). Full suite: 1002 passed.

### Additions

- **`exponential_backoff(max_delay=...)`** (`maple.error.recovery`): optional
  per-attempt delay ceiling (`min(delay, max_delay)`, applied after jitter).
  Default `None` keeps the prior unbounded behavior. Prevents a large
  `max_attempts` from stalling a caller holding a resource across the backoff.
- **MCP tool governance** (`maple.autonomy.register_mcp_tools`): opt-in host
  hooks for untrusted MCP servers — `policy(tool, server_id)` (fail-closed
  default-deny), `namespace=True` (`mcp.<server_id>.<name>`, prevents
  shadowing), `max_tools` cap, and `sanitize_tool_name()`. No hooks =
  registers all tools as before.
- **`HealthMonitor.snapshot()`** (`maple.monitoring`): immediate on-demand
  health read computed from live counters, without waiting for the first
  sampling interval.
- **Resource model v2** (`maple.resources`): `ResourceLifecycle`
  (`RENEWABLE`/`CONSUMABLE`) + `DEFAULT_LIFECYCLES`; `register_resource(...,
  lifecycle=...)`; `release()` refunds only renewable resources (consumable
  budgets stay spent). `ResourceRequest.custom` for arbitrary named numeric
  dimensions (gpu/disk/money/api_calls/energy). New `LeaseManager`/`Lease` —
  exclusive, TTL-bounded holds with monotonic fencing tokens. Additive exports.

### Fixes / hygiene

- Replaced deprecated `datetime.utcnow()` with the non-deprecated naive-UTC
  equivalent (`maple.core.message`, `maple.security.cryptography_impl`);
  serialization unchanged.

### Behavior changes (intentional)

- `HealthMonitor.get_health_summary()` on a fresh monitor now returns a live
  summary instead of `{"status": "no_data"}`.
- Removed library `logging.basicConfig` from 7 modules — a library must not
  configure the root logger. MAPLE's own INFO logs no longer print unless the
  host configures logging.

---

## [1.1.2] - July 2026 - Doctrine wishlist + broker/task fixes

### Fixes

- **Broker double-delivery**: `MessageBroker.send()` enqueued every direct
  message into *both* the basic per-agent queue and the priority
  `MessageQueue`, and the delivery loop drains both — so each message was
  delivered (and each handler fired) twice. `send()` now enqueues into exactly
  one queue (priority queue, with the basic queue as fallback when it is
  unavailable/full). Added a delivered-exactly-once regression test.
- **`TaskQueue` unresponsive shutdown**: the cleanup thread slept with
  `time.sleep(300)`, so `stop()` blocked on its `join(timeout=5.0)` for the
  full 5 s every time — making test teardowns pile up until the suite looked
  hung. The loop now waits on a `threading.Event` that `stop()` sets, so
  shutdown returns promptly.
- **Handler-key case trap** (`Agent.register_handler`): handler keys are now
  normalized to upper-case, matching `Message` (which upper-cases every
  `message_type`). Previously a handler registered as `"work.package"`
  silently never fired for an incoming `WORK.PACKAGE`. Covers the
  `@agent.handler(...)` decorator path too. 5 regression tests. Implements
  enhancement ask #1 from `.Doctrine/integrations/maple.md`.

### Additions

- **Doctrine profile — `WORK.PACKAGE` / `GATE.RESULT` schemas**
  (`maple.adapters.doctrine_adapter`): typed builders + validators for the two
  doctrine protocol message types, beside the a2a/mcp/crewai adapters.
  `build_work_package` / `build_gate_result` return `Result[Message]`;
  `validate_work_package` / `validate_gate_result` check an incoming message;
  `DoctrineAdapter(agent)` dispatches them. Payloads carry artifact hashedrefs
  (via `ArtifactRef`) not prose, so they satisfy the fresh-context verifier
  preset; verdicts are validated against `GATE_VERDICTS`
  (`PASS`/`FAIL`/`BLOCKED`/`WAIVED`). Imported explicitly like the other
  adapters, so `import maple` stays free of the security layer. 34 tests, 100%
  coverage. Implements enhancement ask #4 from `.Doctrine/integrations/maple.md`.
- **Routability / opt-in delivery check** (`MessageBroker.is_routable`,
  `Agent.send(..., require_routable=True)`): `send()` returning `Ok` means
  *enqueued*, not delivered — a message to a nonexistent agent still enqueues.
  `is_routable(agent_id)` reports whether a receiver has a live subscription,
  and `require_routable=True` makes `Agent.send` return `Result.err` with
  `errorType` `UNROUTABLE` instead of a misleading `Ok`. Opt-in — the default
  `send()` behavior is unchanged. 7 regression tests. Implements enhancement
  ask #2 from `.Doctrine/integrations/maple.md`. (Reachability is checked at
  send time; a post-delivery acknowledgement receipt remains future work.)
- **`tokens` resource type** (`ResourceRequest`): LLM token budget is now a
  first-class resource alongside `compute`/`memory`/`bandwidth` — carried
  through `to_dict`/`from_dict` (so it survives negotiation) and handled by
  `ResourceManager` satisfy/allocate/release (numeric, like compute). Lets
  LLM budget negotiation map to loop-engineering caps. 9 regression tests.
  Implements enhancement ask #5 from `.Doctrine/integrations/maple.md`.
- **Fresh-Context Verifier Preset** (`maple.security.separation`): separation
  of duties as a broker-enforced runtime guarantee instead of a convention.
  - `SeparationOfDutiesPolicy` — a per-agent **sender allowlist** (fail-closed
    by default) plus an **artifact-ref-only payload policy** for guarded
    message types (`WORK.PACKAGE`, `GATE.RESULT`), exposed as
    `authorize_send(message) -> Result`.
  - `fresh_context_verifier_preset(orchestrator, builders, verifiers)` — wires
    orchestrator → everyone and each builder/verifier → orchestrator only, so
    a verifier can never route a review back to the author it is judging.
  - `ArtifactRef(path, sha256)` with `of()` / `for_file()` / `to_dict()` and
    the `is_artifact_ref()` validator — content-pinned artifact pointers so a
    builder's prose never travels into a verifier's context.
  - `MessageBroker.send()` **and** `publish()` enforce an attached policy
    (via new optional `SecurityConfig.separation_policy`), raising
    `SecurityError` on violation so `Agent.send()`/`publish()` return
    `Result.err(...)`. A newly-supplied policy is adopted even on the broker
    singleton's re-init, and `set_separation_policy()` is an explicit setter.
  - Hardening (from a fresh-context G4 review): topic fan-out is covered;
    a ref's `path` and dict keys are subject to the prose ceiling; custom
    `guarded_types` are upper-cased to match `Message`; receiver-less sends
    from a listed agent fail closed; deep/cyclic payloads are rejected
    (`PAYLOAD_TOO_DEEP`) instead of overflowing the stack.
  - Enforcement is applied by the in-memory `MessageBroker`; alternate
    transports (`nats_broker`, S2) are out of scope for this change.
  - 52 new tests. Implements enhancement ask #3 from
    `.Doctrine/integrations/maple.md`.

---

## [1.1.1] - March 2026 - S2.dev integration

### Additions

- **S2.dev Durable Streaming**: `S2Broker` and `S2StateBackend` for durable message transport and state persistence via [s2.dev](https://s2.dev)
- **S2 Broker Type**: `BrokerType.S2` registered in `ProductionBrokerManager` with auto-detection from `s2://` broker URLs
- **Adapters Package**: New `maple/adapters/__init__.py` with conditional S2 exports
- **834 tests passing**, 16 new S2 adapter tests

### New Dependencies (optional)

```toml
[project.optional-dependencies]
s2 = ["streamstore>=5.0.0"]
```

---

## [1.1.0] - March 2026 - Autonomous agentic AI

### Major Additions

- **LLM Provider Layer**: Pluggable provider system supporting OpenAI, Anthropic, and compatible APIs (vLLM, Ollama, Together)
- **Autonomous Agent**: ReAct-loop powered `AutonomousAgent` with goal pursuit, multi-step reasoning, reflection, and backtracking
- **Tool Framework**: Extensible `Tool` and `ToolRegistry` with built-in MAPLE tools (send_message, query_agents, read/write state, check resources, establish links)
- **Memory System**: Three-tier memory — `WorkingMemory` (context window), `EpisodicMemory` (task history), `SemanticMemory` (learned facts) — backed by existing `StateStore`
- **Multi-Agent Orchestrator**: `AgentOrchestrator` with supervisor and consensus execution patterns, capability-based team formation
- **MCP Tool Discovery**: Discover and register external MCP server tools as native MAPLE tools via `MCPAdapter`
- **Observability**: `DecisionLogger` and `AgentSnapshot` for full decision tracing and agent state inspection

### Infrastructure Improvements

- **Broker Wiring**: NATS broker auto-detection from `broker_url`, `ProductionBrokerManager` integration
- **Authorization Enforcement**: `AuthorizationManager` auto-initialized in `MessageBroker` when security config present
- **Message Queue & Router**: `MessageQueue` (priority ordering) and `MessageRouter` integrated into broker delivery loop
- **Agent Auto-Registration**: Agents auto-register/deregister in `AgentRegistry` on start/stop
- **Cryptographic Handshake**: Agent handshake uses real `CryptographyManager` (AES-256-GCM) with graceful fallback
- **Circuit Breaker Consolidation**: `TaskScheduler` and `FailureDetector` now use shared `error.circuit_breaker.CircuitBreaker`
- **Agent Metrics**: Built-in counters for messages sent/received/failed, handler errors, processing time
- **S2.dev Integration**: `S2Broker` and `S2StateBackend` for durable streaming via [s2.dev](https://s2.dev), auto-detected from `s2://` broker URLs

### Testing & Quality

- **818 tests passing**, 0 failures
- **80% code coverage** across all modules
- New test suites: LLM providers, autonomous agent, tools, memory, orchestrator, observability, performance optimizer, scheduler, result collector, security init

### New Dependencies (optional)

```toml
[project.optional-dependencies]
llm = ["openai>=1.0.0", "anthropic>=0.20.0"]
s2 = ["streamstore>=5.0.0"]
```

---

## [1.0.0] - December 2024 - Initial release

### Major Changes
- **Protocol**: MAPLE (Multi Agent Protocol Language Engine) Multi Agent Communication Protocol
- **Attribution**: Added comprehensive attribution to Mahesh Vaikri throughout codebase
- **Enhanced Comparisons**: Updated all documentation to compare with major protocols:
  - Google A2A (Agent-to-Agent)
  - FIPA ACL (Foundation for Intelligent Physical Agents - Agent Communication Language)
  - AGENTCY
  - Model Context Protocol (MCP)

### Core Features
- **Rich Type System**: Comprehensive type validation with primitive, collection, and special types
- **Result<T,E> Pattern**: Advanced error handling with explicit success/error types
- **Resource Management**: Built-in resource specification, allocation, and negotiation
- **Link Identification Mechanism**: Secure communication channel establishment
- **Distributed State Management**: Consistency models for large-scale agent systems
- **Message Structure**: Standardized header, payload, and metadata format
- **Communication Patterns**: Request-response, publish-subscribe, streaming, and broadcast

### Security Features
- **Authentication**: JWT-based agent authentication
- **Authorization**: Role-based access control
- **Encryption**: End-to-end message encryption
- **Link Security**: Link Identification Mechanism for secure channels

### Documentation Updates
- **Comprehensive API Documentation**: Complete reference for all MAPLE components
- **Protocol Comparison**: Detailed comparison with competing protocols
- **Usage Examples**: Practical examples for common use cases
- **Best Practices**: Guidelines for effective MAPLE implementation

### Performance Characteristics
- **Scalability**: Support for 10,000+ agents
- **Latency**: 5-15ms message delivery
- **Throughput**: 10,000+ messages per second
- **Reliability**: 99.99% uptime with fault tolerance

### Use Cases
- **Manufacturing Systems**: Industrial automation and robotics coordination
- **Financial Trading**: High-frequency trading agent coordination
- **Smart Cities**: IoT and infrastructure management
- **Autonomous Vehicles**: Vehicle-to-vehicle communication
- **Healthcare**: Medical device and information system coordination

### Technical Improvements
- **Memory Optimization**: Efficient message serialization and processing
- **Network Efficiency**: Optimized protocol overhead
- **Error Recovery**: Circuit breaker pattern and retry mechanisms
- **Resource Optimization**: Dynamic allocation based on agent requirements

### Attribution
All files now include proper attribution:
```
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
```

### Repository Structure
```
maple-oss/
├── maple/                 # Core MAPLE implementation
│   ├── core/             # Type system, messages, result handling
│   ├── agent/            # Agent implementation and configuration
│   ├── broker/           # Message routing and delivery
│   ├── security/         # Authentication, authorization, encryption
│   ├── resources/        # Resource management and negotiation
│   ├── communication/    # Communication patterns
│   ├── error/            # Error handling and recovery
│   └── state/            # Distributed state management
├── docs/                 # Comprehensive documentation
├── html_documentation/   # Interactive web documentation
├── sample/               # Usage examples and demos
└── tests/                # Test suite
```

### Breaking Changes
- Package name changed from `mapl` to `maple-oss`
- Import statements updated: `from maple import ...`
- Protocol name changed throughout documentation

### Future Roadmap
- **Formal Verification**: Mathematical verification of protocol correctness
- **Adaptive Protocols**: Self-optimizing communication patterns
- **Cross-Organization**: Multi-tenant agent coordination
- **Quantum Integration**: Quantum-safe cryptography support

**Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)**
