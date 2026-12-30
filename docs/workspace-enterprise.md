# Enterprise Workspace · private lab

Two people can investigate a question, review the evidence and record a decision across separate gateway processes. A third person inspects activity in Management Studio. Use synthetic data only. Nothing sends a reply or places an order.

This profile runs specialists inside the gateway. For a handbook-only exercise with independent workers, streamed progress and restart recovery, use the [runtime lab](workspace-runtime.md).

## Run the lab

From a checkout in an unprivileged macOS or Linux account, put PostgreSQL 17's `initdb`, `pg_ctl` and `postgres` on PATH. Use Python 3.11 or later. Run in a private terminal.

```sh
python -m pip install -e '.[durable,security]'
python -m tests.workspace_enterprise_lab
```

Keep the terminal open. It prints an array of two launch records. Each contains a Workspace URL and separate red and blue tenant keys. Use the key belonging to the URL you open. The operator can see all synthetic identities. Never copy this output into an issue or shared log.

1. On the first gateway sign in as red Alice. Ask “Can I return an order?” and follow up with “How long?” Check the citation and the steps that produced it.
2. On the second gateway use red Bob's key. Find the saved thread. Submit a revised answer for review.
3. Use a separate profile with red Robin's key. Open the pending request, check the wording and approve the exact revision. Switch back to the author to confirm the receipt. Search and archiving act within the visible tenant.
4. Open the red Studio URL with its own key. Verify the agent usage against the two turns. Blue's Studio should remain empty.
5. Sign out. Press Enter in the launcher to stop both gateways and dispose of this temporary database.

## How a question moves through Workspace

```mermaid
sequenceDiagram
    actor Author
    participant Gateway
    participant DB as PostgreSQL
    participant Router
    participant Researcher
    participant Evaluator
    actor Reviewer
    Author->>Gateway: Question and optional plain text
    Gateway->>DB: Check parent, replay and budget
    Gateway->>Router: Choose one permitted source
    Router->>Researcher: Hand off query and source
    Researcher->>Evaluator: Return candidate and evidence
    Evaluator-->>Gateway: Cited draft or no match
    Gateway->>DB: Commit result, usage and steps
    Author->>Gateway: Submit edited revision
    Reviewer->>Gateway: Approve displayed revision
    Gateway->>DB: Compare revision and record decision
    DB-->>Author: Receipt on refresh
```

The three specialists run deterministic code in the gateway. They share a bounded task and pass evidence to the next step. The evaluator checks support from the selected source. It cannot establish that an uploaded statement is true or validate later human edits. Human review remains mandatory. For model-generated handbook replies use the separate [Qwen team lab](workspace-team.md#add-a-local-model).

## Try another source

Attach a small UTF-8 plain text document, for example a file containing “Orion orders ship every Tuesday.” Ask “When do Orion orders ship?” Keep the file within 4,096 bytes. The gateway can retain a retrieved excerpt as part of a conversation. Follow-ups should include the document again when they need its contents.

For optional inventory discovery, use a trusted synthetic MCP server on the same machine. The only accepted inventory operation is `read`, with one required string argument `item` and no additional properties. Try `/mcp book` without an attachment. The gateway sends the item identifier. Do not point the lab at real inventory. A tool name alone cannot guarantee a server has no side effects.

## Keep the lab across restarts

Use a new disposable cluster with TCP disabled and an empty database named `maple_workspace_enterprise`. Use a dedicated role with permission to create the schema. The socket must be private and owned by your account. Set the actual role and path in each private shell.

```sh
unset MAPLE_PG_HOST
export MAPLE_PG_USER=owner
export MAPLE_PG_DATABASE=maple_workspace_enterprise
export MAPLE_PG_SOCKET="$HOME/maple-lab/.s.PGSQL.5432"
python -m tools.workspace --team --enterprise --init-team
```

Use `python -m tools.workspace --team --enterprise` for subsequent launches. For inventory, add `--mcp-port 8765` if your trusted MCP server listens on 127.0.0.1 port 8765 at /mcp. The lab discovers the operator-approved tool over MCP 2025-06-18. A missing or incompatible server removes inventory from the list. A command fails if the service cannot be verified at dispatch. The synthetic server in [the MCP test](../tests/test_workspace_agents.py) shows the wire format.

This profile requires both flags. It cannot use `--store` or `--qwen`. Enter stops a gateway. Stop both gateways before returning to [the previous profile](workspace-team.md), which uses its own database. No migration of earlier conversations occurs.

## Use local SSO

Decide on the identity configuration **before first launch**. Every gateway on the database must use the same configuration. Its first listener pins either launcher keys or a fingerprint of the complete OIDC account map. A mismatch refuses startup. To try different assignments, use a separate disposable cluster. The operator controls the first launch and database ownership.

For SSO, append `--oidc /private/path/accounts.json` to both commands, including initialization. The file is a JSON object keyed by `red.alice`, `red.bob`, `red.robin` or their blue equivalents. Configure only accounts that should sign in. Each value has exactly these string fields.

| Field | Operator input |
|---|---|
| issuer, authorization_endpoint, token_endpoint | Trusted HTTPS URLs on 127.0.0.1 with a locally trusted certificate. No remote issuer or automatic discovery. |
| client_id | Public client registered for loopback redirects on ephemeral ports at /auth/callback |
| public_key, kid | Pinned RSA public key in PEM format and its key identifier. Never supply a private key. |
| subject | Unique provider subject assigned to this tenant and account |

All fields except subject must match across assignments. The browser sends the configured account and a random tab binding. The gateway uses an authorization code with PKCE and checks the signed subject, issuer, audience, nonce, time and MFA evidence. The identity provider is responsible for authenticating the user and asserting MFA. Workspace bearer keys stay in memory. Sign out to revoke a session on that gateway. Sessions expire after 15 minutes and are limited to 128 per process. Closing a tab alone does not guarantee immediate revocation. Studio still uses separate launch credentials.

## Operate the approval inbox

Alice and Bob share the tenant's author view. Robin can see pending and decided items, with no earlier turn history or tool access. The pending inbox shows the submitted wording. An approval or rejection requires the exact revision. After rejection the author can edit and resubmit. A receipt records a decision in this lab only.

Search filters visible questions, replies and sources in the current list. Visible tabs poll every two seconds. Fast steps may finish between polls. The results table records the three checks for the original answer. Select a specialist for its detail. If another author changes a draft, refresh and compare unsent text before editing again. After a lost response refresh first. Within the open tab Workspace can find the committed run or reuse its identifiers for an unchanged retry.

Completed conversations appear in the archive after 30 days. Authors can archive earlier or explicitly restore a conversation. A manual restoration overrides the automatic age rule. Archiving changes the view and retains text, receipts and evidence. It does not free space or erase data. The lab holds 50 threads per tenant and eight runs per thread. Plan disposal at the end of the experiment.

## Set a synthetic budget

Use the tenant's `studio` URL and key to inspect activity. Use its separate `budget` URL and key to edit limits. The writer has no approval authority. Another tab that tries to save an outdated revision must refresh first. A limit change is also refused during active work.

![Management Studio showing lifetime specialist usage and the budget administrator form](qa/workspace49-budget.png)

The event list covers the last 100 events. Specialist usage covers all committed runs. Each specialist counts Unicode word runs and individual punctuation or symbol characters in its own input. These lexical units are independent of model tokenization. The displayed synthetic price is 100 nanoUSD per unit. For example, 232 units cost 23,200 nanoUSD under this rule. No money changes hands.

- A new tenant starts with 1,000,000 tokens per specialist and 300,000,000 nanoUSD in total. The same ceiling applies independently to each specialist.
- A turn needs room for the maximum 8,192 units per specialist and 2,457,600 nanoUSD in total. Actual usage is recorded at commit. A remaining allowance below this reserve blocks new work even if the next question is short.
- The operator can set either limit to zero to pause new turns. Saved decisions, review and exact committed retries remain available. Setting a new ceiling does not reset prior usage.
- One run per tenant can hold the 60-second reservation. A late worker cannot commit after expiry. A failed external lookup can be retried, so use read-only synthetic tools exclusively.

For integration, see the [browser SDK 1.0.0 contract](workspace-sdk.md). For acceptance evidence, see [local qualification](qa/workspace49.md) and the [security report](qa/workspace49-security.md).
