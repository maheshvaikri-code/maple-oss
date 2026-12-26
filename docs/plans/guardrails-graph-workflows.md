# MAPLE Guardrails and Graph Workflows

Proposal for review · 2026-12-25 · Class L · Enterprise and startup profiles
No implementation or public API approval implied. Cross-component proposal, stored alongside Connect Phase 9. Core owns execution contracts. Connect is one integration.

## G0 · Product brief

A workflow author can require a policy at a particular state transition, including a specific repeated visit to a node. An administrator can enforce mandatory policies across all agents. A reviewer can see why work paused and resume only the approved operation. A worker receiving a recovered run cannot silently bypass an earlier denial or an updated restriction.

Reference case: investigate an invoice with parallel supplier and duplicate checks. Reject invalid invoices, route mismatches to review, and require approval before a high-value payment. Changing amount, currency, payee or destination invalidates approval. Use synthetic receipts and a fake payment handler throughout.

Existing contracts are [Workflow](../../maple/autonomy/workflow.py), [agent execution](../../maple/autonomy/agent.py), [guardrail events](../adr/085-bounded-guardrail-lifecycle-trace-linkage.md), [static durable compilation](../../maple/durable/_graph.py) and [conditional plans](../../maple/durable/_conditional.py). The local workflow supports direct and conditional edges, subworkflows, bounded fan-out and joins, pause, checkpoint, retry and recovery. The private static compiler rejects cycles, conditional edges and local retry policies. The separate conditional plan covers a bounded selector and keyed effect. Preserve these APIs and reject unsupported distributed plans explicitly.

## G1 · Proposed architecture

Extend the existing Workflow with a versioned declarative graph representation and a common policy evaluator. A second executor would duplicate recovery logic. A hook-only approach would let optional observers stand in for required security decisions. Use explicit runtime enforcement points plus separate observation hooks. Reopen ADR 085 for durable decisions and distributed policy scope before implementation.

| Boundary | Example |
|---|---|
| Agent run entry, goal selection, exit | Validate identity, context and allowed output |
| Before and after model, tool, skill, plugin and handoff | Check destination, budget, data disclosure and returned content |
| Before memory read/write and checkpoint | Restrict retrieval and storage of sensitive state |
| Node entry, proposed state update, edge selection and traversal | Validate state schema, amount change and destination |
| Fork, branch start, join and subworkflow return | Enforce branch permissions and deterministic merge invariants |
| Wait, resume, retry, recovery, cancellation and compensation | Revalidate authority and stop replay of ambiguous effects |

Use named boundaries so an author can select a graph version, node, edge, actor, visit count or validated state predicate. A free-running handler cannot be interrupted at an arbitrary line. Expose explicit internal checkpoints for long operations. Evaluate proposed changes on detached data before committing them. Evaluate again at the actual effect boundary even when an earlier check passed. Keep cancellation and safe cleanup possible despite a policy outage.

Mandatory organization, tenant and runtime rules apply alongside workflow, node, edge and extension constraints. Denial wins. Unavailable, malformed or timed-out required rules block execution. Approval pauses and consumes a one-use decision bound to actor, tenant, run, step, arguments, state and effective policy. A review route may target only a declared safe node. Neither routing nor a plugin can override denial. Make redaction a separate explicit transformation followed by validation. Optional observers have no authorization power. No arbitrary code evaluation from graph files.

Persist graph version, policy revision, visit and attempt IDs, decision code, approval reference and checkpoint revision. Pin the graph for a run, enforce current mandatory restrictions on resumption, and explicitly migrate or hold incompatible runs. Protect decisions and transitions with transactional version checks. Use leases and fencing for ownership, stable idempotency keys for supported effects, and manual reconciliation for unknown outcomes. A post-action guard can quarantine output or request compensation. It cannot undo an external action.

## G2 · Delivery sequence and acceptance gates

| Stage | Scope | Required evidence |
|---|---|---|
| 1 | Baseline contracts, threat model, versioned policy bindings and guardrail evaluator | Existing input/output behavior preserved. Invalid configurations rejected. Denial precedence and timeout tests |
| 2 | Sync and async agent enforcement, protected tools, model calls, memory and delegation | Counting spies prove zero dispatch on denial, including approved-tool and resumed paths |
| 3 | Graph authoring and validation, typed state, named nodes, edges, joins, subgraphs and bounded loops | Round-trip definitions, reject unreachable or unsafe routes, missing guards, unbounded loops and merge collisions |
| 4 | Guarded graph transitions, waits, approvals, retries and checkpoints | Invoice scenario exercises normal, refused, manual review, amended approval and recovery branches |
| 5 | Durable graph execution on the existing PostgreSQL authority | Cross-worker revocation, concurrent resume, branch failure, expired lease, policy outage and ambiguous-effect recovery |
| 6 | Harness simulation, route coverage, fault injection, Observe traces, Connect and extension adapters | Replay synthetic cases without real effects. Correlate decisions and costs with no raw prompts, secrets or rejected payloads in telemetry |
| 7 | Visual graph editor, policy placement, validation, diff and run inspection | Keyboard-accessible authoring and read-only audit roles. Draft edits cannot alter active runs. Server enforces permissions |
| 8 | Enterprise qualification, migration, rollback and operator guides | Independent QA, security and compliance review, legacy suites, private multi-worker lab, package verification and rollback exercise |

Start stages 1–4 as a local vertical slice. Freeze shared contracts before parallel work. Compile and advertise supported features per backend. Never silently downgrade a durable request to local execution. Introduce opt-in behavior for existing users. Once mandatory policy is configured, an uninstrumented execution path must refuse the protected operation.

## Review decisions

Recommended first release uses Python builders and versioned JSON, restricted deterministic predicates, named trusted rule implementations, and a visual editor over the same definition. Keep arbitrary remote policy code, external plugin downloads, unconstrained cycles, live payments and production rollout outside this proposal. Skills and plugins can consume the same policy contract as those components are added. No dependency on completing a marketplace.

Require architecture and security review for the execution boundary, data review for retention and access, and AI governance review before any model-assisted policy classification. Keep model judgments advisory. Establish latency and throughput baselines before agreeing to performance targets. Plan cross-host trials and the deferred soak separately after development. Roll back new admissions first, preserve decision history and drain or reconcile active runs under their approved policies.
