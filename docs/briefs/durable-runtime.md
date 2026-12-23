# MAPLE durable execution · product brief

**Approved 2026-12-23 · Class L · base 407e6c8**

[Delivery plan](../plans/durable-runtime.md) · [Proposed architecture](../adr/172-durable-execution-authority.md)

## Customer and promise

A team running Python agents across machines needs to know whether a long-running job actually finished. Today a worker can perform a tool action, die before recording success and leave the next worker unable to tell whether repeating the action is safe.

**Proposed product promise** — Submit once with a stable key, recover by receipt after losing the client, and inspect each consequential action. If the runtime cannot prove that a retry is safe, it pauses and shows the evidence needed to resolve it.

## The acceptance demo

A requester submits a synthetic service ticket. A worker classifies it using a deterministic model fixture, pauses for approval, then posts an update to a test service. Kill the worker immediately after the service accepts the update and before MAPLE records success. Lose the client, restart another worker, and look up the run from a new process.

| ID | What the operator must observe |
| --- | --- |
| A1 | Repeating the original submission returns the same receipt. Reusing the key with different input returns a conflict. An uncommitted submission never returns a successful receipt. |
| A2 | Another worker resumes from the last committed step. The completed classification and approval remain recorded. A stale worker cannot overwrite the result. |
| A3 | With a cooperating external service, the same action key produces one observable update. With an opaque service, the run stops for reconciliation and makes no automatic second call. |
| A4 | The operator sees the timeline, attempts, approvals, current owner, uncertain actions and next safe action. Unauthorized or stale approvals and recovery commands cause no mutation. |
| A5 | Broker loss, worker death and a database outage are exercised separately. After recovery every accepted receipt is accounted for. The operator can drain, restore and verify the installation from the guide. |
| A6 | Existing in-memory, file and Core NATS examples keep their documented semantics. A new user can complete the durable demo locally without a paid service, hosted control plane or model key. |

## Scope for the first release candidate

Self-hosted, one trusted organization, Python workers, versioned step workflows, operator-managed PostgreSQL, bounded retries and waits, durable approvals, safe recovery and an operator CLI. Start with synthetic data. The host supplies identity, authorized worker code and protected connectivity. The default MAPLE install remains usable without a database.

Exclude automatic migration of local jobs, arbitrary Python stack replay, an always-on SaaS dashboard, untrusted code execution, cross-region consensus and universal exactly-once external effects. A separate decision is needed to offer shared infrastructure to unrelated tenants.

**Review state** — Full approval covers distributed agent discovery and registry, cross-host security enforcement, then distributed workflow state. This authorizes the proposed local implementation and additive surface in the plan. No external deployment, publication, paid infrastructure, destructive migration or security exception is requested.
