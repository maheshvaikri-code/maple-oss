# Workspace team lab

Try a support review across two independent processes on one machine. Use synthetic questions only. Approval produces a receipt and sends nothing. For a single process without PostgreSQL, use the [basic preview](workspace.md).

For the separate deterministic agent workflow, local SSO, review inbox and synthetic budgets, see [Enterprise Workspace](workspace-enterprise.md).

## Start a disposable session

Use an unprivileged macOS or Linux account, Python 3.11 or later and PostgreSQL 17 with `initdb`, `postgres` and `pg_ctl` on PATH. From the repository root in a private terminal, run

```sh
python -m pip install -e '.[durable]'
python -m tests.workspace_team_lab
```

Leave the terminal open. The launcher creates a temporary socket-only database and prints two JSON objects in an array. Each object contains a Workspace URL, separate credentials under `tenants.red` and `tenants.blue`, and a Studio URL and key under each tenant's `studio` entry. Keys grant access directly. Keep terminal output out of logs and screenshots. The launcher operator has every key.

1. Open the first URL and use the first object's red `alice` key. Ask “Can I return my order?” and then “How long?” Check the returns article and the 30-day window.
2. In another profile open the second URL with its red `bob` key. Both authors share saved conversations. Visible tabs poll every two seconds. If a saved revision changes while you type, copy any unsent wording before refreshing and reconcile the changes.
3. Submit the reply as Alice. Open the second URL with its red `robin` key. Check the submitted wording and approve the displayed revision. A competing decision on that revision fails. Refresh to recover the recorded outcome after an interrupted response.
4. Open the red Studio URL with its matching Studio key. Refresh to see two turns, submission and approval on one trace. Blue's Studio view should remain empty. Sign out of each tab. Press Enter in the launcher to stop both processes and discard the temporary database.

```mermaid
sequenceDiagram
    participant A as Alice on gateway 1
    participant C as Connect handbook
    participant Q as Local Qwen
    participant P as PostgreSQL
    participant R as Robin on gateway 2
    participant S as Studio
    A->>C: Look up a synthetic policy
    C-->>A: Matching article
    opt Model enabled and article found
        A->>Q: Question, article and up to three prior turns
        Q-->>A: Draft and reported usage
    end
    A->>P: Save turn and evidence atomically
    A->>P: Submit exact revision
    R->>P: Read pending reply
    R->>P: Approve if still current
    P-->>A: Return receipt on refresh
    S->>P: Read tenant event metadata
```

## Keep the database between launches

Use a dedicated disposable PostgreSQL cluster with TCP disabled. Create an empty database named `maple_workspace_lab` and use a role that can create its schema. Set the actual role and socket path in both terminals. Keep the socket in a private directory owned by your account with mode 0700.

```sh
unset MAPLE_PG_HOST
export MAPLE_PG_USER=owner
export MAPLE_PG_DATABASE=maple_workspace_lab
export MAPLE_PG_SOCKET="$HOME/maple-lab/.s.PGSQL.5432"
```

In the first terminal run `python -m tools.workspace --team --init-team` to install or upgrade the lab schema. Existing early Phase 48 databases need this step for the nullable model identifier. Start the second gateway with `python -m tools.workspace --team`. Restart either with fresh keys and check the receipt again. To return to the basic preview, stop both gateways and launch without team options. The database remains separate from `--store`.

## Add a local model

Once initialized, start each gateway that should use the model with the same options.

```sh
python -m tools.workspace --team --qwen qwen3-1.7b --rates 100 300
```

The only model endpoint is `http://127.0.0.1:6930/v1/chat/completions`. Use a trusted local server. Bare `--qwen` selects `qwen3-8b`. A different response model, timeout or malformed reply fails the turn. Check the selected model and refresh before retrying. Without the flag the handbook works offline. Connect allows only the read-only handbook lookup. A lookup miss skips inference.

The example prices are synthetic nano-US dollars per input and output token. For 238 input and 70 output tokens the estimate is (238 × 100 + 70 × 300) / 1,000,000,000 = $0.0000448. Without rates or complete usage, cost is unknown. Check coverage before comparing runs.

## Interpret the evidence

Studio shows up to 100 recent committed events per tenant. Observe derives p95 latency from turns. Submission and review events contribute to the event count. Studio omits questions, replies, receipts, draft digests and caller-supplied IDs. The trace connects events within a conversation. Historical model calls without an identifier stay unidentified.

PostgreSQL serializes writes per tenant and commits each state change with its evidence. Exact retries reuse the saved result. Simultaneous requests may both compute before one wins, so Studio totals cannot reconcile a provider invoice. Database triggers block ordinary updates, deletes and truncation of evidence. The database owner remains trusted and can override those protections.

Plan for 50 threads per tenant and eight turns per thread. Local storage contains conversation text. The lab demonstrates application-level isolation with synthetic roles, a shared database and loopback listeners. Production identity, cross-host failover and message delivery remain outside the preview.

See the [verification results](qa/workspace48.md) and [independent security review](qa/workspace48-security.md).
