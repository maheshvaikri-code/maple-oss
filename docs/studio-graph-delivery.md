# Deliver a graph through Management Studio

Use one project for the design, review and run. The author and reviewer sign in separately. Both use the full Studio navigation. The exercise runs on private PostgreSQL with fixed synthetic handlers. Leave real credentials and business data out of the lab.

```mermaid
sequenceDiagram
    participant A as Author
    participant S as Studio project
    participant R as Reviewer with graph key
    participant P as PostgreSQL
    participant W as Local worker
    A->>S: Save and simulate a version
    A->>S: Propose the saved version
    R->>S: Inspect version and simulation
    R->>S: Approve exact fingerprint
    S->>P: Register the pinned graph
    S->>W: Start independent worker
    A->>S: Confirm inputs and run ID
    S->>P: Submit once under that ID
    W->>P: Claim and checkpoint
    opt Policy requires human approval
        P-->>S: Pending visit
        R->>S: Approve that visit
        S->>P: Grant one decision
        W->>P: Resume and consume grant
    end
    A->>S: Reopen receipt
    S->>P: Read redacted progress
```

## Try the invoice

1. Start the [unified lab](studio-ecosystem.md#start-a-private-exercise). Keep the terminal private. Sign into the author and reviewer addresses with their matching session keys in separate profiles. Give the reviewer the separate `graphApprovalKey`. The workflow submissions key cannot approve a graph.
2. In **Build → Graph Designer**, keep the starter Invoice Review. Choose **Validate**, **Save version**, then **Simulate** and run the simulation. An interruption at the payment rule is expected. Close the report.
3. Choose **Deploy**, check the saved version and simulation number, then choose **Request review**. A later edit requires a new saved version, simulation and approval. A rejected release stays in the history.
4. In the reviewer session, open **Governance → Human Approvals**. Inspect the exact version, rules and simulation. Approve the release using the graph key. This registers the version and starts a worker. It grants no payment approval.
5. In **Execution → Workflow Runs**, select the approved version. Enter 12500, review the amount and confirm. Record the run ID. Check the supplier checks, risk route and pause at Issue Payment.
6. In the reviewer session, refresh **Human Approvals**. Check the run ID, deployment and pending step. Use the graph key to approve that visit. Return to the run and verify completion. Try 9999 to exercise the route without the amount gate.

![Reviewing the release in Human Approvals](qa/graph-release.png)

![A registered invoice awaiting a decision in Workflow Runs](qa/graph-approval.png)

## Operating limits

- Each development or staging environment has a separate private cluster. Staging can [import an approved development version](graph-advanced.md#move-into-staging) and requires its own checks, simulation and decision. The production stage and persistent hosts have no graph delivery port. The existing [fixed-scope listener](registered-graphs.md) remains independent.
- Saved versions can be proposed after a completed or interrupted simulation. Simulation evidence documents a path. It does not prove that every branch is correct. The server binds the version, environment, document and simulation reference to the release fingerprint.
- The lab uses flat graphs of up to 64 nodes and 256 steps. Use **Compose** before saving a reusable design. For unbound tasks the synthetic worker returns 1 for numbers, the string `synthetic` for text and false for booleans except `supplier_ok`, which is true. It takes the first stored selector route. No handler calls a provider or moves funds.
- Each environment permits eight release records including rejections and 32 registered runs, subject to the project budget. Pausing admission blocks new runs. Closing a browser leaves the worker running while the launcher remains open. After a lost response, reopen the same ID before submitting anything else.
- The release catalog lasts for the launcher session. PostgreSQL keeps run progress within that disposable cluster. In the default lab, stopping the launcher discards active releases, workers and registered runs. The optional graph home retains designs and review history. [Recovery mode](graph-restart.md) additionally retains registered runs and requires fresh review. A worker outage requires operator attention. The lab provides no automated failover or recovery of a terminated lab.
