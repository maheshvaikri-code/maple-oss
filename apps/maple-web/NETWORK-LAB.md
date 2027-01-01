# Web Network · private Studio lab

Design a browser workflow, finish its checks offline and hand the result to a second browser for review. Follow a single job through peer acceptance, a supervised agent team and independent approval.

**What actually runs** — browser handlers, IndexedDB checkpoints, separate browser contexts, an HTTP loopback gateway, a SQLite relay, [Agent Harness](../../docs/agent-harness.md), Connect policy checks and Observe events. **What is simulated** — partner domains, federation, background scheduling, model responses, MCP transport and deployment versions. No message leaves the computer. Studio uses the [same graph and validation rules](NETWORKS.md) as the signed desk and private SDK.

![Studio designer, saved browser checkpoints and the versioned queue](../../docs/qa/web-network-lab-designer.png)

## Start a private session

Use a trusted POSIX workstation with Python 3.12 in a virtual environment, SQLite, `/usr/bin/wc`, Node 22+, npm and a recent Chrome with IndexedDB and Web Locks. From the repository root in a fresh checkout run

```sh
python -m pip install -e .
npm --prefix apps/maple-web ci --ignore-scripts
npm --prefix apps/maple-web run build
PYTHONPATH="$PWD" python apps/maple-web/mesh_lab.py
```

Open the printed URL in separate tabs or browser profiles. Use a disposable profile and synthetic data only. The terminal displays one-time codes for each identity. Anyone with terminal access can assume every role. Protect it. Codes and sessions have a 15-minute lifetime. Type `codes` to replace unused codes. Signing in again replaces that identity's previous token. Press Return to close the launcher and discard the server databases.

| Red tenant | Blue tenant | Authority |
| --- | --- | --- |
| alice | bob | Design and run browser checks, sync, reassign an open offer and branch approved work |
| pat or lee | maya | Register a topic and authorize one simulated lookup for an assigned job |
| sam | kim | Select a team version, pause, resume, advance one accepted job and export telemetry |
| robin | jules | Inspect pending evidence and approve or deny the exact revision |

## Try the full workflow

1. Sign in as **alice**. Choose **delivery** and **Route first**. Select **Create local run** and **Advance run**. The routing result is now committed. Advance twice more to finish policy and handoff. With **Parallel**, the first two checks run together.
2. To try offline operation, disconnect the tab after loading the page. Advance the saved run. Reconnect before syncing or reloading Studio. To test restart, reload the tab, obtain a fresh code from the terminal and sign in as the same person. Select the saved run in the same profile and origin.
3. In another browser context, sign in as **pat** and select **Register peer** for delivery. The simulated registration lasts five minutes. Register again to renew. If Lee also registers, Alice can reassign an open offer. Only the currently assigned peer can accept.
4. As **sam**, select **Use release 2**. As Alice, select **Sync handoff**. If acknowledgement is lost, retry sync on the same saved run. As Pat, select **Refresh network** and **Accept and authorize lookup**. This grants one synthetic policy read for the displayed topic.
5. As Sam, refresh, pause ticks, roll back to release 1 and resume ticks. Select **Run one tick**. The accepted job still runs release 2. The operator advances the entire local team in that request. No unattended process continues when the browser closes.
6. As **robin**, inspect the replay and choose **Approve output** or **Deny output**. Runners cannot read pending or denied frame text. Approval releases the result to the tenant. As Alice, refresh and expand **Replay**. **Branch job** starts another offer under the currently selected release with no inherited approval.
7. As Sam, choose **Export Observe events**. The download contains a workflow event and a functional evaluation for each terminal job. Protect the downloaded file. Server shutdown does not remove it.

## Architecture and trust

```mermaid
flowchart LR
  subgraph Browser
    Editor[Studio designer] --> Engine[Private graph engine]
    Engine <--> DB[(IndexedDB)]
  end
  Engine -->|UUID and topic| G[Loopback gateway]
  Peer[Peer browser] <-->|Register and accept| G
  Ops[Operator browser] -->|Manual tick| G
  Reviewer[Reviewer browser] -->|Exact revision| G
  G <--> R[(Tenant relay)]
  G --> C[MAPLE Connect]
  C --> M[In-process MCP fixture]
  G --> A[Agent Harness]
  A <--> S[(Private team journals)]
  G --> E[Observe and evaluation export]
```

The browser sends a topic label and request UUID. It never supplies a model, role, URL, policy result, executable handler or command. The server treats the browser as untrusted. Authenticated grants, registry, peer confirmation, Connect checks and human review are authoritative. Browser checks are a local preparation step. They cannot attest that a client ran a particular graph.

```mermaid
sequenceDiagram
  participant A as Runner
  participant R as Relay
  participant P as Peer
  participant O as Operator
  participant H as Agent Harness
  participant V as Reviewer
  P->>R: Register one synthetic topic
  A->>R: Sync with stable key
  R-->>A: Job ID, assigned peer, pinned version
  P->>R: Accept topic and revision
  O->>R: Tick accepted job
  R->>R: Commit claim and check handbook
  R->>H: Run bounded specialist team
  H-->>R: Review checkpoint
  V->>R: Inspect and decide on exact revision
  R->>H: Record independent decision
  R-->>A: Release frames only after approval
```

### What survives interruptions

| Boundary | Recovery |
| --- | --- |
| Saved browser run | A committed wave can be reopened from the same lab, origin and browser storage. Running or held claims cannot be silently retried. A cold Studio reload needs the launcher and new sign-in. |
| Lost sync response | A Web Lock serializes local senders. The relay compares tenant, actor, UUID and intent. Retry the same saved run to recover the original receipt. |
| Missing or expired peer | Register an eligible peer for the matching topic. Refresh. Reassign before acceptance if necessary. No automatic fallback to another tenant. |
| Interrupted host callback | A running or deciding claim stays fenced. Exceptions become held. Inspect evidence. Never issue a new key to retry an uncertain effect. |
| Stale decision or configuration | Refresh and check the current revision. Pause affects new ticks only. A rollback changes future team selection and cannot undo completed work. |
| End of lab | The server discards the private databases. A fresh lab has a different browser scope. IndexedDB can persist locally until the browser clears it. Use a disposable profile. |

### Implementation limits

- [Browser engine](src/continuity.ts) accepts at most 64 connected acyclic nodes. Each ready wave shares the remaining budget in declaration order. Limits are 65,536 tokens per graph, 60 seconds per wave and 4,096 UTF-16 units per input or frame. Synchronous handlers must cooperate with cancellation. Host-registered skills and predicates are trusted. A conditional node can inspect a declared dependency. The fixed editor exposes three nodes, two layouts and three synthetic topics.
- The browser keeps at most 100 runs per scope. It retains complete frames and a sync receipt. Browser storage is local data, not an authorization boundary. The [relay](network_relay.py) retains 256 jobs and 64 registered peer identities per tenant. Only the simulated name `partner.test` is allowed. There is no DNS lookup or external connection.
- The [host](mesh_host.py) uses release 1 for research and policy verification. Release 2 adds a separate check of both prior records against the canonical article. The two versions use separate journals. The built-in fixture reports 36 synthetic tokens per turn. The dashboard counts completed jobs, matching evaluations, failed outcomes including denials and holds, and host usage. The counts exclude browser work and external billing.
- The [launcher](mesh_lab.py) binds to loopback with exact Host and Origin checks, one-use identity exchange and per-route permissions. It permits 60 authenticated or exchange requests per minute across this lab. Refresh manually. No service worker, background synchronization, persistent sign-in or extension changes are installed.
- Replay reads receipts. Branches start fresh. The simulated team selector is independent of [signed static-site upgrades](FLEET.md#roll-back-a-signed-network-desk). Production identity, cross-host scheduling, partner authentication and deployment remain separate work.

## Verify the private profile

From the root after building, with Chrome installed, run

```sh
export PYTHONPATH="$PWD:$PWD/apps/maple-web"
python -m pytest -q -o addopts= apps/maple-web/tests/test_network_relay.py apps/maple-web/tests/test_mesh_lab.py
node apps/maple-web/tests/continuity.mjs
python apps/maple-web/mesh_lab.py --check
```

The standalone engine test supplies assets in memory to verify reopening during an outage. The integrated Studio test exercises real sign-in, offline advancement, lost replies, release pinning, review and export. See [qualification evidence](../../docs/qa/web-network-lab.md).
