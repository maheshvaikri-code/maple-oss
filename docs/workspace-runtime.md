# Workspace with durable workers

Use this local lab to watch three worker processes answer a handbook question and recover the same request through a second gateway. Use synthetic data only. The [Enterprise lab](workspace-enterprise.md) remains the choice for attachments and local MCP inventory. Those inputs stay off this queue.

## Try a review

On macOS or Linux, use a private terminal, an unprivileged account, Python 3.11+ and PostgreSQL 17 with initdb, pg_ctl and postgres on PATH. From a checkout run

```sh
python -m pip install -e '.[durable,security]'
python -m tests.workspace_runtime_lab
```

1. Keep the terminal open. It prints two launch records with fresh synthetic keys. Keep these out of screenshots and logs. Open the first URL with its own red Alice key.
2. Ask “Can I return my order?” Expand **Run events** to inspect stage transitions and attempts. Compare the answer with the cited returns policy. Edit and submit for review.
3. Open the second URL in a separate profile with its red Robin key. Approve or reject the exact submitted revision. Refresh Alice's view to check the local receipt. Nothing sends the reply.
4. Use the red Studio reader URL and key for usage and the separate budget administrator for limits. Compare with blue, which should have no activity. Sign out and press Enter in the launcher to stop the processes and dispose of the temporary database.

![Dark Workspace with three completed stages and a returns draft](qa/workspace50.png)

## Execution and recovery

```mermaid
sequenceDiagram
    actor Alice
    participant A as Gateway A
    participant DB as PostgreSQL
    participant W as Three worker processes
    participant B as Gateway B
    Alice->>A: Submit question with run ID
    A->>DB: Reserve budget and enqueue versioned work
    loop Router, researcher, evaluator
        W->>DB: Claim stage and checkpoint outcome
        A-->>Alice: Stream ordered stage metadata
    end
    alt Connection lost
        Alice->>B: Refresh as Alice and resume if pending
        B->>DB: Inspect same run and finalize under lease
    else Connected
        A->>DB: Save answer and usage
    end
    Alice->>B: Read saved draft for review
```

The gateway uses MAPLE DurableClient. Each registered DurableWorker serves both tenant namespaces for one stage. PostgreSQL retains questions, limited prior history, stage inputs and outputs, usage and decision evidence. Archiving hides a conversation from the active list and leaves its records intact. The launcher and database owner are trusted. This is single-machine process recovery. It does not establish cross-host availability or isolation from a database administrator.

| Symptom | Operator action |
|---|---|
| Missing stream or gateway | Refresh on either gateway as the same author. If no draft was saved, use **Resume request** for the original body. After a crash allow the 60-second gateway lease to expire. A committed replay reads current state without charging again. |
| Waiting for workers | The gateway waits about 35 seconds. Restart the missing worker and resume. A pure stage can be reclaimed after its three-second renewable lease expires. |
| New turns or budget edits blocked | One unresolved request reserves capacity per tenant and protects its parent against changes. Finish it first. Other authors cannot take it over. |
| Failed task or uncertain inference | Stop and inspect the task evidence. Never resubmit with a new ID to bypass the block. The default launcher has no operator resolution action. The separate [incident lab](workspace-operations.md) can retire its own terminal reservations without changing the durable outcome. A terminal failure can leave the tenant blocked for the rest of the lab. Preserve required evidence privately and start a fresh disposable lab. |

## Restart processes separately

For a longer recovery exercise, prepare a separate disposable PostgreSQL 17 database named maple_workspace_runtime with a private Unix socket in a directory with mode 0700. Use the same trusted lab owner and environment in each shell. Adjust the example socket and user to your cluster.

```sh
unset MAPLE_PG_HOST
export MAPLE_PG_SOCKET="$HOME/maple-lab/.s.PGSQL.5432"
export MAPLE_PG_USER=owner MAPLE_PG_DATABASE=maple_workspace_runtime
```

Start one command per terminal in order. Use --init-team only on first initialization. For subsequent gateway starts use the second command. See [local SSO](workspace-enterprise.md#use-local-sso) for optional identity configuration.

```sh
python -m tools.workspace --team --enterprise --runtime --init-team
python -m tools.workspace --team --enterprise --runtime
python -m tools.workspace_runtime_worker router
python -m tools.workspace_runtime_worker researcher
python -m tools.workspace_runtime_worker evaluator
```

To reproduce a delayed stage, start the evaluator only after the author sees the wait message. Resume through the second gateway. Stop each process with Enter. To roll back, stop this profile and launch the earlier Enterprise lab against its own separate database. Never point an older gateway at runtime tables.

## Model and budget limits

Offline execution is the default. An optional operator configuration adds --qwen qwen3-1.7b or --qwen qwen3-8b to **every** command from initialization onward. The database pins that choice. The automated suite uses simulated responses. A [separate local trial](qa/workspace50.md#local-qwen-trial) verified qwen3-1.7b with synthetic questions. The optional adapter sends synthetic context and up to three prior turns to the loopback service on port 6930, with a 12-second timeout and a 512-token generation limit. Missing handbook evidence skips inference. Generated wording requires human verification. An uncertain model call stops automatic recovery.

Studio model usage is separate from the synthetic lexical budget. The lab estimates 100 nanoUSD per input token and 300 per output token. Missing usage remains unknown. These are test rates. See the [SDK stream contract](workspace-sdk.md#stream-a-runtime-turn) and [execution decision](adr/263-workspace-runtime.md).
