# MAPLE Studio · Enterprise capability inventory

Studio lets a signed-in operator inspect a workspace and review policy changes. Managed profiles add directory administration and selected fleet controls. A runtime feature can exist without a Studio screen. **The main gap is the path from observing an issue to safely resolving it.** For example, the operator can inspect an assigned task but cannot resolve an uncertain payment from its run detail.

[Light theme](qa/studio-capabilities-light.png) · [Dark theme](qa/studio-capabilities-dark.png) · [Run the lab](management-studio.md) · [Test results](qa/studio-capabilities.md)

[Workbench](studio-workbench.md) now adds paged history, separate workflow queues, lab-only approval, evaluation breakdowns, offline tools and manifest comparison. The table priorities classify the original inventory. They are not a count of remaining defects.

[Studio 27](studio-evidence.md) adds an ordered graph editor, comparison across adjacent Observe windows, read-only installation status for an attached workspace manager and synthetic evaluation receipts. Remote campaign submission remains unavailable.

[Studio 28](studio-governance.md) adds exact run correlation, skill and plugin inspection, hook readiness checks, distributed connector reports, conditional routes, parallel joins and review proposals. Only a disposable lab author can enable, disable, rotate or revoke a synthetic binding. Production connector administration and workflow deployment remain outside Studio.

[Studio 29](studio-29.md) links incident recovery guidance to task evidence, adds historical Observe trends and checks extension owner, permission and release declarations. Its separate submissions lab executes approved synthetic graphs in memory. The regular Studio launcher cannot activate this queue.

[Ecosystem](studio-ecosystem.md) groups this coverage into 50 searchable functional areas and documents the lab controls and standalone paths.

## Inventory

The tables contain 98 coverage entries across the checkout. Some describe roles, prerequisites or overlapping responsibilities. These are neither 98 distinct products nor 98 unresolved defects. Each row links to implementation evidence, describes the operator boundary and proposes follow-up work. The priorities apply to the next step in each row.

| Detailed inventory | Rows | P0 | P1 | P2 |
| --- | ---: | ---: | ---: | ---: |
| [Core, protocol, state, transport, agents, workflows and pools](studio-core-coverage.md) | 33 | 12 | 18 | 3 |
| [Observe, Connect, Harness, Bot, Graph Designer, Web, tools and adapters](studio-app-coverage.md) | 32 | 14 | 13 | 5 |
| [Roles, session profiles, governance, engineering and recovery](studio-operator-coverage.md) | 33 | 18 | 12 | 3 |

P0 items are prerequisites before enabling the corresponding production administration. P1 items improve operator productivity. P2 items expand integrations. An absent integration is not a reason to grant a broad service credential.

## Try a real workflow

In the [disposable lab](management-studio.md), open the author workspace. Press **Switch theme** at sign-in or in the header. The initial setting follows the operating system. A manual choice lasts for this page and does not write browser storage.

1. In **Capabilities**, search for “registry” and choose **Open Agents**. The 30 entries are a curated navigation guide to the larger inventory. **In Studio** opens a view. **Check setup** opens a view whose detail depends on configured sources. Other labels identify separate tools, other session types and lab exercises. Directory administrators remain in their own console.
2. Search for “supplier” and filter by **Active**. Choose **Assigned runs** next to Atlas. The match uses the exact agent ID recorded on tasks. Lease status alone cannot establish worker readiness.
3. Search for “reconcile”, select **succeeded**, then **View run**. Check the workflow ID, stage order and recorded assignments. **Clear filters** also removes the agent constraint. Filters stay in memory during refresh and navigation.
4. Studio searches the first 100 registrations ordered by ID and up to 50 recent runs. A zero result only covers that snapshot. Check the timestamp, source health and any stale-data notice. Use Workbench for older pages and the authorized runtime client for full receipts.
5. In **Capabilities**, search for “Telegram”. Delivery requires the separate Connect tool. Search **Workbench → Connect** for the contract. No provider connection, token request or message send occurs.

## Proposed delivery order

| Priority | Work to complete | Acceptance before enabling |
| --- | --- | --- |
| P0 | Bind each session to a verified tenant, workspace, role and configured services. Retain separate administrator and emergency scope. | Prove cross-tenant denial, expiry, revocation, failed-source behavior and audit attribution with independent custodians. Never display unavailable data as healthy. |
| P0 | Qualify the existing workflow queues for managed production review. Keep access-policy review separate. | Bind decisions to exact task, effect, actor and version. Reject stale, repeated and self-approved requests. Reconcile provider receipts before retries. |
| P0 | Establish production operations for pools, credentials and recovery. | Show redacted health and restore evidence. Exercise rotation, rollback, fencing and loss of telemetry. Keep promotion outside the browser until independent controls, operating targets and sustained tests are approved. |
| P1 | Extend incident details with complete attempt history and runtime node receipts. | Find older runs with scoped pagination. Correlate agents, task attempts, graph nodes, approvals, traces, evaluations, token usage and cost. Distinguish unavailable, partial and zero values. |
| P1 | Qualify the disposable submission flow for durable review with independent credential custody. | Validate a versioned graph, preview guardrails, run a Harness scenario and submit a permitted immutable definition with an idempotency key. Verify cancellation and replay boundaries. |
| P1 | Verify host declarations against deployed permissions and actual plugin versions. | Show versions, owners, permissions, limits, approval requirements and redacted outcomes. Keep secrets out of the browser. Only enable writes after the P0 controls pass. |
| P2 | Link Bot, Web, mailbox and external integration workspaces. | Preserve application boundaries and enforce independent authorization at each destination. Qualify accessibility, retention and failure handling for each integration. |

These are proposed milestones. Existing [three-host evidence](qa/studio-multisite.md#final-three-host-handoff) covers one supervised synthetic handoff. Production and geographic resilience, independent custody, and the deferred 24-hour soak remain unqualified.
