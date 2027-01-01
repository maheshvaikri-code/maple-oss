# Enable production workflows

Use this path for an operator-installed graph with trusted handlers. An operator proposes a pinned version and a different database login approves it. PostgreSQL admits new registered runs for that version. The private Studio lab and its saved drafts remain separate. Opening a page, signing in or changing a browser flag never promotes a draft.

![Managed Studio showing an approved invoice release and its worker](qa/production-runtime.png)

## What changes

| Component | Production path | Site responsibility |
| --- | --- | --- |
| Graph Designer, Workflows, Durable | Run a registered graph from Studio or a trusted submitter. PostgreSQL stores receipts, policy decisions, checkpoints and release history. | Review the graph and handlers together. Convert lab steps to registered nodes explicitly. |
| Agents, model gateway, guardrails | The supplied text worker uses a MAPLE Agent, a pinned OpenAI-compatible endpoint, one model step, input limits and a local quota. | Approve the endpoint, data handling, model, spending ceiling and model quality. |
| Connect, MCP, messaging | A host can bind a granted Connect operation to a declared effect node. | Supply a reviewed adapter, authentication, upstream event validation and downstream idempotency. No public webhook is installed. |
| Observe, Evals, Test Harness | The worker writes redacted timing and outcome events. Use separate evaluation and regression campaigns before approval. | Centralize monitoring and alerts. Archive evidence and set retention for private run state. |
| Studio, governance | Managed MFA or SSO, dedicated submission or observation login, release status and recent changes. | Provision identities, separate duties, rotate credentials and protect the operator terminal. |
| Worker pools, schedules, distributed infrastructure | Supervised worker processes and UTC interval submission use durable run IDs. | Supply service supervision, time synchronization, backup, failover and capacity management. |
| [Bot and Workspace](production-dialog.md) | Send a cited, independently approved draft to the registered text worker. Reopening a review preserves its receipt. | Bind each host session to the correct project and role. Protect the private review store. |
| [Web Fleet and Web Network](production-web-host.md) | Handoff from verified Fleet runs and completed Network referrals. A separate reviewer confirms the exact referral revision and release. | Authenticate sessions, retain review evidence and qualify real peers separately. Browser permissions stay unchanged. |
| [Agent Harness, Mailbox and A2A](production-tasks.md) | Classify reviewed results and validated incoming tasks with the registered triage worker. Two transports carrying the same envelope share a receipt. | Verify the sender domain independently, enforce gateway grants and honor durable receipts before acknowledging delivery. |

These integrations are private host calls. Applications keep their existing launch modes. The [qualification record](qa/production-qualification.md) distinguishes the local model trial, a bounded remote worker exercise and outstanding site tests.

## Choose an operations path

- For one workspace follow the procedure below. [Managed release sessions](production-admin.md) can perform individual decisions from Studio after owner installation. Use a separate login and authentication profile per person.
- For multiple workspaces start with the [campaign guide](production-rollout.md). Generate the manifests first, install each as described below and use the campaign commands for **both** decisions. Individual CLI and Studio controls do not apply the additional evaluation and pilot gates.
- Configure [health polling](production-health.md) before sending traffic. Route alerts through the site monitor. A worker heartbeat alone cannot establish successful completion.
- When upgrading an existing gate, reinstall the SQL as owner and reapply the dedicated grants before starting the new sessions. Refresh the [trusted recovery evidence](restore-evidence.md#production-release-checks) after verifying the upgrade.

## 1. Prepare a release

Use a reviewed source checkout on a private POSIX host with Python 3.11+, the durable, security and llm extras, and a dedicated PostgreSQL 14+ database. The text worker needs an OpenAI SDK exposing DefaultHttpxClient. Use a private socket or verified TLS. Keep owner, worker, operator, approver, submitter and observer credentials in separate service environments. Never grant ordinary logins table writes, owner membership or superuser access. Allocate a unique workspace per tenant in this database. Review backup and restore before enrolling.

Commands below run from the checkout. Use a private writable directory outside it. The examples assume a preapproved local model endpoint. Generating and validating a manifest make no model calls.

~~~sh
umask 077
export RUNROOT="$HOME/.config/maple/procurement"
mkdir -p "$RUNROOT/worker"
export RELEASE="$RUNROOT/answer.json"
python -m tools.production_agent --endpoint http://127.0.0.1:6930/v1 \
  --model local-model manifest northstar procurement r1 > "$RELEASE"
python -m tools.production --manifest "$RELEASE" validate
~~~

Use a fresh filename for each release. Distribute the same reviewed bytes to each role as its own mode 0600 regular file in a trusted directory. No links or secret values. Compare the printed fingerprint through an independent channel. Schema 1 holds tenant, workspace and up to 64 deployments. Each entry contains version, implementation and a [registered graph document](registered-graphs.md). Pin a new implementation and version for any behavior change. The text profile binds endpoint, model, instructions, token limit, tenant and profile revision. Independently verify the installed code and dependency build. A configuration fingerprint alone cannot attest to the worker binary.

## 2. Install and grant

Set MAPLE_PG_DATABASE, MAPLE_PG_USER and MAPLE_PG_SOCKET in each role's environment. For TLS use MAPLE_PG_HOST, MAPLE_PG_PORT and MAPLE_PG_CA instead of the socket. Inject MAPLE_PG_PASSWORD privately where required. As schema owner, during a maintenance window with traffic stopped, run

~~~sh
python -m tools.production --manifest "$RELEASE" install
~~~

This enrolls the **whole workspace** for registered graph admission. Start with a fresh workspace. The installer adds a database trigger shared by registered runs. Other workspaces retain their prior behavior. Core schema, dispatch, enrollment and individual definitions can commit separately. On error keep traffic stopped, inspect installed pins and rerun with the same reviewed manifest after fixing the cause. Never repurpose a version to replace a conflicting pin.

Provision the following example LOGIN roles separately. As owner grant access after installing the routines, including when upgrading an existing installation.

~~~python
import os
from pathlib import Path
from maple.durable import Database
from tools._production_gate import grant_observer
from tools._production_manifest import load

owner = Database.from_env()
bundle = load(Path(os.environ["RELEASE"]))
for login, role in [("sender", "submitter"), ("releaser", "operator"),
                    ("checker", "approver")]:
    owner.grant(login, bundle.workspace, role)
for item in bundle.deployments:
    owner.grant("runner", bundle.workspace, "worker", item.capability)
    grant_observer(owner, "observer", item)
~~~

Review the underlying [registered roles](registered-graphs.md) too. Operator and approver are workspace roles with existing runtime powers. A release approval and a human decision at a workflow checkpoint are separate actions. Use distinct people and unique logins. Remove installation credentials from runtime environments.

## 3. Start the worker and activate

As runner, configure [private credential rotation and spend reservations](production-provider.md) using MAPLE_MODEL_KEY_FILE or inject MAPLE_MODEL_KEY from the site secret manager. Use a private 0700 worker directory owned by the service. Supervise this foreground command and allow graceful SIGTERM drain.

~~~sh
python -m tools.production_agent --endpoint http://127.0.0.1:6930/v1 \
  --model local-model serve "$RELEASE" answer@r1 "$RUNROOT/worker" agent-01 \
  --tokens-per-minute 10240
~~~

Use HTTPS for remote endpoints. The worker rejects a changed model or endpoint, blank questions and questions over 4096 UTF-8 bytes. The provider has a 15-second HTTP timeout, no SDK retries and no redirects. The worker uses a 60-second lease. Set a supervisor deadline for hung calls. The quota charges 1024 units per attempt in one-minute windows shared by processes using the same quota.db. It is a reservation, independent of the provider bill. Allocate per-host budgets explicitly. Protect observe.db and quota.db from other tenants.

Use separate authenticated terminals. Read status before every change. These revision numbers apply to a fresh release only.

~~~sh
# releaser
python -m tools.production --manifest "$RELEASE" status answer@r1
python -m tools.production --manifest "$RELEASE" propose answer@r1 --revision 0
# checker, after comparing the exact fingerprint and verifying worker readiness
python -m tools.production --manifest "$RELEASE" status answer@r1
python -m tools.production --manifest "$RELEASE" approve answer@r1 --revision 1
~~~

The checker may use reject instead. On STALE_REVISION reread and review the decision again. A live registration is required at approval. Readiness measures registration against the capability. Independently monitor provider health and queue age. Losing the last worker after activation can leave admitted work waiting.

## 4. Submit and inspect

As sender, only after the site authorizes model traffic, use one of these examples. Each can incur provider costs.

~~~sh
printf '%s' '{"question":"Summarize the purpose of an invoice."}' |
  python -m tools.production --manifest "$RELEASE" event answer@r1 orders delivery-001
printf '%s' '{"question":"Explain payment terms."}' |
  python -m tools.production --manifest "$RELEASE" schedule answer@r1 daily 86400 --slots 1
~~~

Authenticate inbound events before invoking the command. Use non-sensitive opaque IDs. Acknowledge upstream only after receiving the durable run ID. Repeat ambiguous submissions with the same principal, source, ID, version and input. Changed data conflicts. Interval schedules submit the current UTC slot immediately, then each new slot until stopped or the slot count is reached. Downtime skips elapsed slots. Keep names stable and clocks synchronized. Each slot can be acknowledged more than once with the same receipt.

For Studio, provision [managed sign-in](studio-identity.md) and the normal governance and reporting connections. MAPLE_RUNTIME_USER and MAPLE_RUNTIME_DATABASE with MAPLE_RUNTIME_SOCKET or verified TLS must point to the runtime reader. On that same database set MAPLE_PRODUCTION_PG_USER to a dedicated sender for an author or observer for a reviewer, with MAPLE_PRODUCTION_PG_PASSWORD when required. Use separate listeners per individual. Keep the listener private.

~~~sh
python -m tools.management_studio --tenant northstar --workspace procurement \
  --role author --identity "$RUNROOT/author.json" --production-manifest "$RELEASE"
~~~

Check **Settings → Environments** for the exact version, fingerprint, worker count, activation and revision. Open **Build → Workflows** to submit typed inputs or inspect a receipt. Reviewers can inspect progress. Release changes require the host CLI or [dedicated Studio release sessions](production-admin.md). Author and reviewer sessions retain their existing permissions. Keep sensitive answers and inputs in protected runtime storage. The worker ledger records outcome, duration and a hashed trace.

## 5. Pause, reconcile and roll back

Before planned cutover, fence writes and use the [workspace recovery procedure](restore-evidence.md#production-release-checks) to record the approval history, active and pending releases, admission trigger and workflow state together. The full inventory also requires the coordination, exchange and succession schemas. Verify those prerequisites in the recovery environment before capturing the reference. Keep the reference and its independently recorded digest outside the database failure domain. After a restore, compare before allowing submissions or worker execution. A matching status page alone cannot verify historical approvals.

~~~sh
# releaser, after confirming the current revision is 2
python -m tools.production --manifest "$RELEASE" pause answer@r1 --revision 2
~~~

Stop ingress and schedules. Pause blocks new runs for the active version. Existing receipts remain recoverable and workers drain accepted work. Check pending proposals separately and have the checker reject any unwanted candidate. Pause does not revoke upstream credentials or cancel an in-flight request. In an incident also isolate the affected worker and provider access. For uncertain effects compare independent provider receipts before any reconciliation. Never generate a fresh ID to repeat an unknown effect.

For rollback, restore the prior reviewed manifest and matching workers, propose that prior capability and obtain fresh independent approval using current revisions. Retain the newer workers until their runs are reconciled. Keep the admission trigger installed. For storage recovery restore the entire database, roles, manifests and private ledgers into isolation, verify history and reconcile with external receipts before reconnecting. Exercise failover, capacity, restore and alerting in the target environment before permitting customer traffic.

See the [local verification record](qa/production-runtime.md).
