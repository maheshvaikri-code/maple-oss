# Run a registered graph independently of Studio

For real handlers, follow the [production activation guide](production-runtime.md) before granting access. A managed listener uses the installed release catalog in Build → Workflows. A saved lab draft requires a separate reviewed graph and worker implementation.

Use this path when work must survive a closed browser or a worker restart. A trusted host installs a reviewed graph in PostgreSQL. A separately supervised worker executes one committed transition at a time. Studio submits typed inputs and observes the run. The disposable [execution threads](graph-threads.md) keep their own storage, permissions and synthetic approvals.

```mermaid
flowchart LR
    D[Saved Designer document] --> R[Operator review]
    H[Handler release] --> R
    R -->|Define immutable version| P[(PostgreSQL)]
    S[Studio author] -->|Submit with run ID| P
    P -->|Ready or expired lease| W[Registered worker]
    W -->|Guard checks and checkpoint| P
    A[Independent approver] -->|Grant exact pending visit| P
    P -->|Redacted progress| V[Studio viewer]
    P -->|Uncertain effect| O[Reconciliation operator]
```

For a visual design-to-run walkthrough use [unified Management Studio](studio-graph-delivery.md). The exercise below opens a dedicated listener with a preconfigured graph.

## Try the isolated exercise

From a source checkout with the Studio test dependencies and PostgreSQL tools available, run `python -m tests.studio_graph_runtime_lab`. Keep the terminal private. It shows two loopback addresses and their temporary session keys. Open the author address, sign in and choose **Build → Graph Designer**.

1. Choose **invoice@r1** under **Registered execution** and enter an integer amount below 10000. Choose **Review run**, check the amount and choose **Confirm run**. Record the run ID and close the page. Reconnect, paste the ID into **Run ID** and choose **Open run** to check completion.
2. Use 12500 for a second request. Check the status from the reviewer window. An approval is required. The reviewer page cannot issue it.
3. For this synthetic exercise only, type `approve RUNID` into the fixture terminal, substituting the second receipt ID. Inspect the updated status. A blank line ends the disposable fixture.

![The invoice run paused at Release after Prepare completed](qa/registered-graphs.png)

The fixture uses local PostgreSQL and a separate worker. Its terminal is a test controller. Never use this launcher for real identities or payments.

## Configure a trusted host

Use Python 3.11 or newer with the durable extra. Give each principal its own database credentials. A Database instance connects using a private Unix socket or verified TLS. Follow the [durable runtime setup](durable-runtime.md) for connection settings. A workspace must be unique within its PostgreSQL authority.

| Principal | Access | Responsibility |
| --- | --- | --- |
| Schema owner | Dedicated installation login | Install the authority, pin approved versions and grant roles |
| Submitter | submitter | Submit and read its own requests |
| Worker | worker for one explicit capability | Discover, claim and publish permitted steps |
| Studio observer | graph_observer for one capability | Read bounded progress without state values or approval power |
| Approver | approver | Check the pending state in a trusted client and grant one visit |
| Operations | operator | Inspect and reconcile uncertain work, retire compromised versions |

In the authoring lab, save the graph, reopen its exact version and copy the full definition from **Graph JSON**. Preserve graph, policy, positions and effects. Review the exact exported JSON alongside the trusted Python handler release. Use **Compose** before saving if reusing another design. The guarded database compiler accepts a flat, typed graph. The lab's runtime child bindings and agent choices are separate. Each registered handler must implement its declared writes. Classify every task that might change an external system as an effect. Keep effects out of parallel branches and fork sources.

### Owner setup

The following functions take already authenticated database objects. Run the owner function once per release, outside the web process. Create the named login roles separately. Installing the optional dispatch routine before grants ensures the restricted logins can invoke it.

```python
from maple.durable.graph_runtime import Deployment, grant_observer, install_dispatch, serve

def register(owner, document):
    deployment = Deployment(document, "procurement", "r1", "invoice-build-17")
    owner.install()
    install_dispatch(owner)
    deployment.define(owner)
    owner.grant("sender", deployment.workspace, "submitter")
    owner.grant("runner", deployment.workspace, "worker", deployment.capability)
    owner.grant("reviewer", deployment.workspace, "approver")
    grant_observer(owner, "observer", deployment)
    return deployment
```

Register a complete Studio document of at most 512 KiB with 1–64 flat nodes and the original `studio` policy tenant. The workspace replaces the Studio policy tenant at explicit registration. The deployment pins the graph, rules, effects and implementation identifier. A change requires a new version. The identifier is an assertion by the administrator. Verify artifact integrity and control the worker image separately. Never let a request supply code, import paths or a handler registry.

### Worker and application

The supervisor provides the same reviewed document and identifier to every process. Use a unique worker ID per active process and a stop event with `is_set()` and `wait(seconds)`. The example below expects the caller to provide its trusted handlers and database login.

```python
def run_worker(worker_db, document, worker_id, handlers, stop):
    deployment = Deployment(document, "procurement", "r1", "invoice-build-17")
    return serve(worker_db, deployment, worker_id, handlers, stop,
                 lease=30, interval=0.5)
```

The handler mapping must cover every node exactly. Use integer, number, string or boolean inputs matching the graph. A worker lease lasts 1–300 seconds. The idle polling interval is positive and at most 60 seconds. For a bounded batch, set `max_steps` to a positive transition count and supply a separate shutdown deadline. Idle waits do not count as transitions.

To opt a fixed-scope Studio listener into registered execution, call
`tools._studio_graph_runtime.attach(source, db, [deployment])` before serving its StudioData source. Use a dedicated submitter login for the author and a dedicated graph_observer login for the read-only reviewer. The authority distinguishes database principals. Users sharing a listener's database login share that principal's visibility. Keep the host on loopback and enforce access at the host boundary.

### Operational decisions

| Observed state | Action |
| --- | --- |
| ready | Check that a matching worker has a current registration and capability grant. |
| leased | Allow the task to finish. A replacement may reclaim an expired pure step. |
| awaiting_approval | Inspect the exact pending checkpoint via deployment.plan.status. A different principal may call deployment.plan.approve with that request ID and a bounded TTL. |
| needs_reconciliation | Stop retries. Compare independent provider evidence with the execution key. An operator can close the uncertainty with deployment.plan.resolve and an evidence reference. |
| failed | Inspect the guarded workflow and handler release before authorizing a new request. |
| completed or resolved | Retain the receipt. Resolution closes uncertainty without asserting successful completion. |

Use stable run IDs. After a lost acknowledgment, check the original ID before submitting again. Never generate a second ID to retry an uncertain effect. Pure handlers may run more than once. For an external provider, use a durable idempotency key scoped by workspace and execution key, a bounded request timeout and independent receipts. A lease cannot interrupt a hung Python function. Use process supervision and size the lease for the worst-case task duration. A stopped service should drain in-flight work, then exit. Inspect database availability, policy status and grants before restarting a failed worker.

For recovery, [compare the restored authority](restore-evidence.md) against separately held evidence and verify the deployed handler image. Keep the old writer fenced. The offline exercise covers cold restoration. Qualify standby promotion and recovery objectives independently.

## Studio protocol

Authenticated same-origin POST requests to `/api/graph-runtime` are available only on an explicitly configured listener. The catalog reports registered topology and typed inputs. Submission takes a capability, run ID and inputs. Status requires the original capability and run ID. The browser receives bounded operational metadata. The host retains checkpoint values, approval IDs and detailed audit evidence. No HTTP operation installs handlers, changes policy, grants approval or resolves an effect.

Run IDs contain 1–128 ASCII characters, beginning with a letter or digit and continuing with letters, digits or `_.:-`. Keep IDs opaque and free of personal information. The same submission with the same ID reuses the run. Changing its input conflicts. The browser checks progress every two seconds while a run is active. After a failed status request, choose **Refresh status**.

See the [execution contract](plans/graph-runtime.md#frozen-interface--approved-local-development), [guarded authority](distributed-guardrails.md) and [verification evidence](qa/graph-runtime.md).
