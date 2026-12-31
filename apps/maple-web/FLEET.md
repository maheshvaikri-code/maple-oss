# MAPLE Web Fleet

Run a synthetic support workflow in Studio, approve one checkpoint in a second tab and compare the outcome with a denied branch. The browser can close while two local Python workers continue. PostgreSQL holds the queue, checkpoints and decisions **only for the lifetime of the lab**.

[Start](#start-the-lab) · [Embed](#use-the-private-sdk) · [Operate](#operate-the-lab) · [Rollback](#roll-back-a-signed-network-desk) · [Evidence](../../docs/qa/web-enterprise.md)

## Start the lab

Use a private interactive terminal on a trusted POSIX workstation. Run as an ordinary user. Have Python 3.12 in a virtual environment, PostgreSQL 17 server tools including `initdb` and `pg_ctl` on PATH, Node.js 22+ and npm. From the checkout root in a fresh environment run

```sh
python -m pip install -e '.[durable]'
npm --prefix apps/maple-web ci --ignore-scripts
npm --prefix apps/maple-web run build
TMPDIR=/tmp PYTHONPATH="$PWD:$PWD/apps/maple-web:$PWD/apps/maple-bot/src" python apps/maple-web/fleet_lab.py
```

Open the printed loopback URL in separate tabs. Each code is a secret for one sign-in and expires in 15 minutes. Type `codes` in the terminal to replace unused codes. A session lasts up to 15 minutes and lives in tab memory. Sign out before leaving. Press Return at the terminal to stop the workers and discard the database.

1. Sign in as **alice**. Queue **support** with **Delivery** and **3** units. Refresh until the run awaits review. Note the run ID and inspect the policy and tool receipt.
2. Sign in as **robin** in another tab. Open that run, verify the inputs and approve the displayed checkpoint. Refresh Alice’s history. The completed run should show a passed check and 25 estimated tokens.
3. As Alice, select the first checkpoint, change the inputs to **Access** and **4** units and queue a branch. As Robin, refresh and deny the new review. Compare the two histories. Denial should stop the simulated action and pass the policy check. The original stays intact.
4. Sign in as **sam**. Pause both workers, queue another run as Alice and resume one worker. Refresh to see work progress. Export Observe events, then revoke Alice. Her next authenticated request should fail. Revocation lasts for the rest of the lab.
5. Use **bob** and **jules** to repeat the runner and reviewer exercise in the blue tenant. Red runs should be absent.

## How a run survives a worker restart

```mermaid
flowchart LR
  S[Studio tabs] --> C[Same-origin Fleet SDK]
  C --> G[Loopback gateway]
  G --> A[Host grants and session checks]
  A --> D[(Private PostgreSQL)]
  W[Local worker processes] <--> D
  W --> T[WorkflowTimeline]
  T --> R[Registered offline handlers]
  R --> H[Connect handbook read]
  T --> D
  D --> O[Observe and evaluation projection]
  O --> G
```

```mermaid
sequenceDiagram
  participant A as Runner
  participant G as Gateway
  participant D as PostgreSQL
  participant W as Worker
  participant R as Reviewer
  A->>G: Submit workflow, input and request UUID
  G->>D: Reserve budget and queue once
  G-->>A: Run ID
  W->>D: Claim an unlocked run and inspect timeline
  W->>D: Commit checkpoint and pause for review
  R->>G: Decide on run ID and exact digest
  G->>D: Record decision and requeue
  W->>D: Resume from durable evidence
  A->>G: Read outcome or branch with a new UUID
```

Workers use row locks and skip claimed work. A replacement worker checks the durable timeline key before running another segment. An ambiguous execution stays pending for inspection. Do not resubmit it with a fresh key. Closing a tab or losing a worker preserves committed data while PostgreSQL is available. Exiting the launcher destroys the whole lab. There is no production supervisor, replication or disaster recovery in this profile.

## Use the private SDK

Build the local tarball with `npm --prefix apps/maple-web run pack:sdk`. Its private `@maple/web/fleet` export provides the same client as Studio’s `/fleet-sdk.js`. Use it in a trusted **same-origin** browser module. The gateway serves a fixed inventory of files. See the [working integration](../../tools/studio/fleet.js) and [typed example](tests/fleet-consumer.ts).

```ts
import { signIn } from "@maple/web/fleet";

export async function startRunner(code: string) {
  const client = await signIn(code);
  const key = crypto.randomUUID();
  const submit = () => client.submit("support", { topic: "delivery", units: 3 }, key);
  return { submit, refresh: client.snapshot, logout: client.logout };
}
```

Create one runner per intent in this example. If a response is lost, call that same closure again. Keep the same key and input until the acknowledgement is clear. A different payload, actor or operation under that key is rejected. After a reload, inspect history before deciding whether to start new work. Never place codes or tokens in URLs, logs or persistent storage.

| Authority | Methods and boundaries |
| --- | --- |
| All signed-in roles | Read tenant history and details with `snapshot` and `get`. Read projected Observe records with `events`. End the session with `logout`. |
| Runner | `submit` and `branch`. Use an eligible checkpoint index, digest and a fresh UUID per new branch. Pass an empty object for unchanged input or the complete validated context for an editable checkpoint. |
| Reviewer | `decide(id, digest, approved, key)` binds an independent decision to the displayed checkpoint. Refresh stale state and review it again. |
| Operator | Inspect access history, `dispatch` with the current worker revision and `revoke` a registered actor in the same tenant. |

## Operate the lab

- **Trust.** The [gateway](fleet_gateway.py) checks the exact host and origin. The verifier supplies issuer and subject. Only the host grant map assigns tenant, actor and role. The [launcher](fleet_lab.py) uses disposable codes. Anyone with terminal access can assume every lab role. Never expose this server to a network or substitute customer identities.
- **Workflows.** [Host registrations](fleet_skills.py) pin support and escalation at v1. Review source, validation, editable fields, deterministic cost and factory together before adding another version. Retain old definitions while runs depend on them. Only pure offline handlers are eligible. Parallel work is one unit and needs a separate review node. No uploaded code, arbitrary tools or live models run here.
- **Limits.** Billing, access and delivery are the only topics. Units must be integers from 1 to 20. The estimate is 10 plus 5 per unit. A 100-token cap rejects 19 and 20 before dispatch. The tenant reservation ceiling is 100,000. These estimates are independent of provider billing. History shows the most recent 100 runs. Inspect the selected run for synthetic state and receipts.
- **Recovery.** Pause stops new claims after the current step. A heartbeat only records the last contact. Refresh before issuing another control change. If a response is lost, inspect the current revision. If a run is pending, preserve the lab for inspection. Observe exports omit input content. Treat actor identifiers, access decisions and local downloads as private.
- **Scope.** The [offline extension](README.md) keeps its original exact-page permissions. The [HTTPS and MCP exercises](NETWORKS.md) are separate. This profile grants no account access or external writes.

## Roll back a signed network desk

This CLI manages the static asset inventory from [deploy.mjs](deploy.mjs). It does not migrate Fleet databases or upgrade running Python processes. Follow [Build your first desk](NETWORKS.md#build-your-first-desk), stop its server and keep the same terminal in `apps/maple-web`. For this exercise, change the name in the temporary project’s `network.json` to `second` and build a second site with the same trusted signer.

```sh
npm run web -- build "$lab/project" "$lab/site2" --key "$lab/keys/private.pem"
pin="$lab/keys/public.pem"
node releases.mjs install "$lab/store" "$lab/site" --public "$pin"
node releases.mjs upgrade "$lab/store" "$lab/site2" --public "$pin"
node releases.mjs rollback "$lab/store" --public "$pin"
node releases.mjs serve "$lab/store" --public "$pin" --port 4185
```

Keep the trusted public pin outside the private operator-owned store. Each change verifies the selected bytes and atomically switches the selection. Restart serving to activate the selection. Rollback selects the previously retained version. If a writer crashes and leaves a lock, stop writers and investigate the store before recovery. Never bypass verification or serve from an untrusted store.
