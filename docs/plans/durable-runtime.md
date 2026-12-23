# MAPLE durable execution · delivery plan

**Approved 2026-12-23 · local evaluation build available**

[Qualification results](../qa/durable-qualification.md) · [Installation and recovery](../durable-runtime.md)

**Development cadence updated December 23 by the product owner.**
Use a two-minute reference run during development. With a fresh isolated
test database and the durable schema installed, run the following command.

```sh
MAPLE_TEST_POSTGRES=1 python -m benchmarks.durable_load --seconds 120 --rate 25 --workers 8 --step-ms 50 --progress-seconds 60 --reserve-gib 40
```

Require all 3,000 calls, exact receipt reconciliation and the latency
limits below. Defer the 24-hour full-rate run until development is complete
and the release candidate is frozen. Keep the original release thresholds.
The background light soak is independent of this development check.

[Customer acceptance demo](../briefs/durable-runtime.md) · [ADR-172](../adr/172-durable-execution-authority.md) · [Current distributed verification](../qa/distributed-agents.md)

## Recommendation

Build an **optional self-hosted durable mode** for teams that run consequential agent workflows on more than one machine. Keep the lightweight runtime. Let a developer submit work, close the client, lose a worker and recover the outcome from a receipt. Give an operator a safe answer to “can I retry this action?”

Use one PostgreSQL database for durable work. Keep NATS optional for live messaging. Ship a working recovery demo first. Expand into approvals, workflow scheduling and operations only after demonstrating correct recovery. Treat general-purpose workflow orchestration as a build-versus-integrate decision.

**Approved scope** — Authorize the local roadmap below, the proposed additive interface, and evaluation of an optional PostgreSQL driver under repository policy. Use synthetic workloads with no paid model calls. Keep the existing license, default install and released contracts. The endpoint is a tested local release candidate. Publishing and infrastructure changes remain separate.

## What exists at 407e6c8

| Evidence | Engineering implication |
| --- | --- |
| [Distributed agents](../adr/171-distributed-agent-requests.md) and [live QA](../qa/distributed-agents.md) | Independent Python processes exchanged 64 correlated replies over two loopback servers. That proves messaging on one machine. The registry, active requests and queues remain local. |
| [Run storage](../../maple/autonomy/runs.py), [workflow checkpoints](../../maple/autonomy/workflow.py) and [lease design](../adr/036-cross-process-durable-fencing-leases.md) | Reuse the identities, checkpoint concepts and failure vocabulary. Separate file writes cannot provide one atomic distributed transition. |
| [Invocation deduplication](../../maple/autonomy/invocations.py), [tool replay](../adr/107-agent-tool-result-replay.md) and [journal](../../maple/autonomy/replay.py) | Retained success can be reused. The interval between an external action and recording its result still needs an explicit policy. |
| [Task queue](../adr/130-bounded-durable-local-task-queue.md), [outbox](../adr/123-durable-notification-outbox.md) and [state store](../../maple/state/store.py) | Preserve the local choices. Verify cross-process version races before reuse. A read followed by replacement under an instance lock is insufficient evidence of distributed ownership. |
| [NATS implementation](../../maple/broker/nats_broker.py) and [security assessment](../qa/distributed-agents-security.md) | Probe reconnect without another send, stalled consumers, poison messages and concurrent drains. These are test hypotheses. Preserve policy refusals. Refresh the audited environment and distinguish runtime exposure from development tools. |

## Competitive standard

These are documented capabilities, not benchmark results. Reproduce the same ticket workflow with the same fake provider, payload, resources and fault points wherever supported. Record setup time, dependencies, operator actions, repeat calls, latency and recovery evidence. Label untested or incompatible cases explicitly.

| Reference | Customer expectation | MAPLE release proof |
| --- | --- | --- |
| [Temporal recovery](https://docs.temporal.io/workflow-execution) and [activity idempotency](https://docs.temporal.io/activity-definition) | Execution survives a worker failure and external operations have a retry contract. | Crash after the external commit. Compare recovery correctness and operational complexity with a Temporal-backed activity. |
| [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) and [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | State and human decisions survive interruption. | Restore a paused run on another worker, inspect its checkpoint and reject a stale approval. |
| [CrewAI Flows](https://docs.crewai.com/en/concepts/flows) | Developers can persist and resume a Python workflow without writing recovery infrastructure. | Time a clean checkout through first successful recovery using one documented example. |

The differentiator to test is a single reviewable history of **what the agent decided, who approved it, what the provider acknowledged and what remains unknown**. No market-leadership claim until comparable evidence exists.

## Proposed developer and operator surface

The [local pilot](../durable-runtime.md) implements the core surface. See [verification](../qa/durable-runtime.md) for remaining work.

- An optional `durable` install extra. A configured store is required in durable mode. No schema creation during import or implicit upgrade at worker startup.
- A separate `DurableClient` with `submit`, `status`, `history`, `result` and `cancel`. Submission accepts an immutable workflow version, input and caller key. A receipt contains the run ID, version and acceptance time. A caller timeout leaves the job queryable.
- A `DurableWorker` registers allowlisted, versioned steps and their retry or reconciliation policy. Reuse existing MAPLE tools and handlers through adapters. Persist data and versions, never executable Python objects.
- A `maple durable` command group for schema checks, worker lifecycle, run inspection, approval, reconciliation, drain and recovery diagnostics. Writes require authorization, a reason and the expected state version. Show the proposed action before consequential changes.
- No changes to the meaning of `Agent.send()` or `Agent.request()`. Existing local jobs finish on their original runtime. Move new submissions by explicit configuration. A durable run cannot silently switch backends.

## Delivery sequence

Estimates are planning ranges in engineering weeks for a small team with parallel work, not calendar commitments or a background task. Re-estimate after the first crash demonstration. Each milestone ends in a runnable increment and an evidence report.

| Phase | Estimate | Deliverable and exit condition |
| --- | --- | --- |
| **0 · Baseline and contracts** | 1 week | Capture present behavior and environment. Verify supported Python and driver combinations, license, audit, local PostgreSQL availability, failure classes and authorization matrix. Freeze record versions, state transitions, receipts, conflict semantics and test fixtures. Run the same fault scenario against a small Temporal comparator or document an unavailable comparison. |
| **1 · Recovery pilot** | 2–3 weeks | Implement one versioned step, durable receipt, guarded lease, keyed effect, result lookup and inspection. Kill a worker before and after each commit. Lose all broker traffic. Two competing processes recover the same job without a stale commit. Show the opaque-effect pause. **A1–A3.** |
| **2 · Recoverable workflows** | 2–3 weeks | Add ordered steps, bounded fan-out and join, durable timers, retry budgets with jitter, cancellation and version pinning. Reuse committed model results. Crash mid-join, roll worker versions and verify no completed branch is reissued. **A2–A4.** |
| **3 · Approval and recovery operations** | 2 weeks | Durable approval, expiry, revocation, audit trail, operator reconciliation, CLI and protected status lookup. Run the complete ticket demo with both provider types and two authorized roles. **A3–A5.** |
| **4 · Distributed hardening** | 2–3 weeks | Durable worker registration with expiry, queue authorization, workload limits, fair claims, database loss and partition handling. Integrate optional wakeups only on measured need. Test reconnect, rejected identities, stale workers and a rolling upgrade. Verify across independent hosts when available. **A2, A4, A5.** |
| **5 · Release candidate** | 2 weeks | Package optional dependencies, run soak and recovery drills, restore a backup, rehearse rollback, publish local comparison results and validate docs from clean installs. Deliver a local wheel, example, runbooks, release checklist, QA evidence and open risks. **A1–A6.** |

**Planning envelope** — 11–14 engineering weeks across the six phases. The first decision-quality pilot is targeted for the end of weeks 3–4. A smaller team, missing infrastructure or comparator integration can extend this. No cloud, provider or paid-service budget assumed.

**Pilot decision rule** — Continue the native design if one database can satisfy the recovery oracle, the team can operate it, and the supported workflows fit bounded step execution. If correctness requires a second authoritative scheduler or arbitrary code replay, stop expansion and present a Temporal-owned orchestration option with MAPLE activities. Never run two independent retry owners. Avoid changing product scope without approval.

## Multi-agent execution after approval

The lead owns contracts, integration, evidence and decisions. Run up to three independent workers at once after freezing their shared contracts. Serialize schema changes and shared public exports. Use separate branches or worktrees and small reversible commits.

| Workstream | Primary responsibility | Handoff |
| --- | --- | --- |
| Database engineer | Migrations, transaction boundaries, fencing, indexed claim queries, backup and restore | Conformance fixtures and transaction traces |
| Runtime engineer | Worker lifecycle, workflow adapter, recorded tool effects, cancellation and approvals | Deterministic fake services and executable demo |
| SRE / integration engineer | Crash harness, transport probes, metrics, CLI and runbooks | Independent receipt and effect ledger, reproducible failure timelines |

At each milestone run fresh-context code, security and QA reviews. Co-sign the data contract and threat model before implementation. Keep deployment and destructive operations outside the workers' remit. Reconcile the full suite on the integrated commit. At each session boundary record the commit, completed criteria, failed commands, risks, next test and any decision needed under `docs/qa/`. This allows the next session to resume without relying on chat history.

## Release gates

The original targets below remain the release criteria. The QA report records measured subsets. Capture hardware, database durability settings, data size, network topology, versions, seeds, load and raw results. Never lower a failed target silently.

| Gate | Test and passing condition |
| --- | --- |
| Receipt accounting | Use an external test ledger for 10,000 submissions with duplicate keys, conflicting input and lost client replies. After recovery every acknowledged ID has one authoritative run. Zero silent losses or conflicting terminal states. |
| Ownership and partitions | Use 2 then 8 worker processes. Isolate a worker for longer than a 15-second test lease, reassign its task and reconnect it. Reject every stale mutation. With healthy storage and spare capacity target p99 recovery start within 30 seconds of worker loss over at least 100 trials. |
| Side effects | Kill the worker before intent, after intent, after the remote commit, before local commit and after local commit. With a cooperating sink require one recorded external effect per stable key. With an opaque sink require zero blind retries of uncertain actions. Check retries after provider key expiry. |
| Human control | Exercise concurrent approve and cancel, approval expiry, changed input, duplicate decisions and unauthorized access. Require zero unauthorized changes. Verify no dispatch after a committed cancellation wins the claim race. Account for already in-flight actions. |
| Broker and database loss | Drop every wakeup, isolate a database client and restart the broker. Database recovery alone resumes eligible work. No successful durable admissions without commit. Bound queues and reject overload explicitly. |
| Steady load | Provisional reference load of 25 submissions/s, 4 KiB inputs, 8 workers and a deterministic 50 ms step. Measure p50/p95/p99 and saturation. Target p95 receipt under 250 ms and p99 ready-to-start under 2 s. Run a 24-hour soak with no leaked leases, pending waiters or unbounded backlog. |
| Restore and upgrade | Migrate a fresh database and a populated copy, exercise mixed worker versions and restore into an isolated database. Measure actual recovery time and the backup loss window. Keep dispatch paused until reconciliation. No host-loss or failover claim without independent-host evidence. |
| Usability and security | A new operator completes the local recovery demo within 15 minutes with prerequisites installed. Verify CLI errors, secret-free traces, install without optional dependencies, all existing transport contracts and fresh dependency audit. No mandatory test silently skipped. |

**Operational evidence** — Export ready depth, oldest eligible age, claim latency, lease loss, stale-owner refusals, retry exhaustion, approval age, unresolved effects and recovery time. Correlate structured events by run, step, attempt and action ID. Keep those high-cardinality IDs out of metric labels. Demonstrate a stalled-work alert, drain, restore and operator resolution using the runbook.

## Risks and decisions

| Risk | Owner and checkpoint | Response |
| --- | --- | --- |
| An irreversible tool call completes during a crash | Runtime lead · before first pilot dispatch | Require explicit effect policy and provider capability. Default to reconciliation on uncertainty. |
| Database contention or scheduler complexity | Database lead · pilot exit | Measure locks, query plans, fairness and failure recovery. Revisit engine ownership before adding workflow breadth. |
| Untrusted peers, replay or sensitive payloads | Security and data leads · schema review and every release | Limit trust domain, authenticate operations, minimize persisted data, verify deletion and prevent unauthorized cross-workspace access. |
| Local tooling or dependency gaps | SRE · phase 0 | PostgreSQL and container CLIs were absent from the inspected PATH. Establish an isolated, policy-compliant local test environment and repeat the earlier environment audit. |
| Pressure to claim full distribution too early | Product owner · every milestone | Separate messaging, durable processing, host-loss recovery and external effects in the evidence. Publish only the guarantees demonstrated. |

**User decision, 2026-12-23** — Full plan approved. The distributed
delivery order overrides the initial phase grouping. Establish discovery and
registry, then cross-host security enforcement, then distributed workflow
state. Keep the recovery pilot as a technical decision gate. Local testing,
packaging and independent review are authorized. External release is held.
See [implementation contract](durable-contract.md).
