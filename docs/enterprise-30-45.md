# Local enterprise qualification

Use these checks to decide which capabilities warrant a supervised pilot. Exercise only synthetic fixtures. This work does not approve a production installation, customer credentials, remote failover or an external provider.

## Review evidence · 30–31

In the existing [two-role lab](studio-29.md#synthetic-human-review), the launcher operator can opt in to final decision receipts on a trusted POSIX host. Use a dedicated empty directory outside the checkout on a local filesystem that supports private permissions, hard links and directory sync.

~~~sh
archive=$(mktemp -d)
printf 'Receipt directory %s\n' "$archive"
python -m tests.studio_lab --submissions --review-receipts "$archive"
~~~

Give author and reviewer separate sessions. Deliver the independent key to the reviewer only. Confirm the workflow digest through an independent channel. Keep the launcher's output private. Reject an unexpected policy, scope or digest. Never copy a secret into a draft.

~~~mermaid
sequenceDiagram
    participant A as Author
    participant L as Disposable lab
    participant R as Reviewer
    participant D as Private archive
    A->>L: Submit scoped draft
    R->>L: Inspect exact digest and decide
    L->>L: Verify role, key, scope, policy and draft
    L->>D: Persist redacted decision when enabled
    alt Storage error
        L-->>R: Block execution
    else Approved
        L->>L: Consume approval and invoke fixed handler
        L-->>R: Return in-memory result
    end
~~~

The receipt schema is `maple.studio.receipt/1`. A write or sync error leaves the draft unresolved. It cannot run or be decided again during this session. Check the directory before reconciling any uncertain outcome.

The archive retains a digest of the scope, proposal digest, policy version, action, role and timestamp. Compare the proposal digest to the one shown in Studio. A receipt proves only what the lab recorded. The host owner can modify files. Digests can link repeated submissions. Protect them accordingly. An approval receipt cannot confirm execution or restore authority. Treat a lost response as unresolved until the operator reconciles it. Never auto-resubmit. Restart discards all drafts, sessions, keys and run results. The lab never reads back decisions. Omit the option for memory-only operation. The operator owns retention and disposal after the drill.

See [operational verification](enterprise-verification.md) for the subsequent session, installation, backup and workload checks.

[Observe AI controls](observe-ai-controls.md) extend phases 36–38 with signed comparisons and a local budget shared across processes. Provider reconciliation and calibrated customer datasets remain open.

## Local qualification

[Phase 41](workflow-interop.md) compares portable workflow topology and execution in Core and the Web SDK.

[Phase 40](retrieval-lifecycle.md) checks scoped persistent retrieval in a separate offline trial. The original acceptance command retains its in-memory negative control.

[Phase 39](connect-qualification.md) exercises the three local lookup handlers separately from the declaration-only enterprise acceptance command.

From the repository root in the development environment, run the checks once before repeating them. The runner does not accept workflow files, endpoint addresses, keys or provider settings.

~~~sh
python -m tools.enterprise_acceptance
python -m tools.enterprise_acceptance --iterations 20
node apps/maple-web/tests/studio-operations29.mjs --receipts
~~~

The browser check additionally needs local PostgreSQL, Chrome and the pinned Web dependencies. It uses ephemeral role sessions. Keep the receipt directory out of backups intended for runtime restoration.

| Phase | Local evidence | Remaining enterprise gate |
| --- | --- | --- |
| 30 | Final review receipt and in-memory dispatch | Persistent execution excluded by owner |
| 31 | Role, tenant, workspace and independent key checks | Validate customer identity lifecycle, revocation and tenant boundaries |
| 32 | Stable canary cohorts, promotion, rollback and version pins | Supervised fleet rollout |
| 33 | Imported version and installed CLI metadata when available | Signed packages, container and Kubernetes install and upgrade trials |
| 34 | Logical timers and serialized duplicate claims across version changes | Durable multi-worker timer and history compatibility trials |
| 35 | Corruption checks and in-process checkpoint restore | Restore on a fresh host and measure regional recovery objectives |
| 36 | Match model and evaluation traces and detect replay drift | Incident reconstruction across services |
| 37 | Two prompt versions, four pinned cases and regression checks | Representative dataset, calibrated human labels and release thresholds |
| 38 | Offline routes, abstention and simulated charge limits | Real provider accounting and shared budgets |
| 39 | Validate declarations and run three fixed handlers in separate processes | Partner certification and untrusted plugin isolation |
| 40 | Scoped SQLite, permission filtering before ranking, expiry, deletion and pinned restore | Independent checkpoint service, distributed revocation and backup retirement |
| 41 | Core and Web SDK execution of stateless chains and fork/join groups | Stateful migration, vendor-specific imports and durable history comparison |
| 42 | [Verify signed build evidence](evidence-verification.md), runtime files, notice and license | Independent signing custody, provenance assessment and compliance review |
| 43 | [Invoice load and MAPLE/Temporal worker recovery](workflow-benchmarks.md) | Matched production workloads, representative traffic and independent hosts |
| 44 | [Two-role Studio rehearsal with decision receipts and response loss](studio-pilot.md) | Customer acceptance in a supervised pilot |
| 45 | [Fresh-process repeatability and explicit release blockers](#repeatability-gate) | Deferred 24-hour soak, operational sign-off and release approval |

The installation result `source-only` means no installed distribution was found. Even `metadata-matched` checks only version and CLI entry point. A matching hash detects changes relative to a trusted reference. The local exercise recomputes its reference for each run, so retain the reported hash separately for comparisons between builds.

The checkpoint verifier trusts the latest digest held in the same controller. It never saves Studio workflows. The synthetic prompt suite uses word counts as tokens. Charges in nano-US dollars are illustrative. Timing includes fixture setup and runs sequentially, without warmup. Interpret small samples as smoke checks only.

A failed exercise stops the run. Isolate the first failed check using the corresponding test module before repeating it. Do not infer promotion from exit code zero. The report always keeps release readiness false.

## Repeatability gate

From the root of a trusted development checkout with the test dependencies installed, run

~~~sh
python -m tools.enterprise_qualification
~~~

No session key, service or customer data is required. The Durable runtime CI job runs the same command on pull requests to main and again on main. Read its JSON in the job log for the revision under test.

~~~mermaid
flowchart LR
    A[Start interpreter] --> B[20 iterations per exercise]
    B --> C{Complete and consistent?}
    C -->|No or timeout| D[Fail and retain earlier aggregates]
    C -->|Yes| E{Three batches complete?}
    E -->|No| A
    E -->|Yes| F[Local checks passed]
    F --> G[Release gates remain open]
~~~

Each interpreter runs delivery, review, lifecycle and quality sequentially. A full run covers 60 iterations of each exercise, 240 in total. Evidence must match across batches. Timings can vary. Compare the per-batch median and nearest-rank p95 in nanoseconds for the same exercise. With 20 samples the p95 is the nineteenth sorted observation. Interpreter startup is outside those measurements and inside the 30-second process deadline.

Check `passed` and `completed_batches` together. Exit 0 requires three complete batches. On failure, exit 1 leaves only earlier validated batches in the report. Run `python -m tools.enterprise_acceptance --iterations 20` in the same checkout to isolate fixture failures. Check the environment for dependency or resource issues if the single run succeeds. Investigate drift before repeating a failed gate.

The batch report omits fixture hashes, child output and exception details. Fresh interpreters share the same checkout and host. A consistent result can repeat the same mistake. The gate exercises the four local fixtures only. Consult the table above for separate deployment, recovery, benchmark, identity, browser and pilot evidence. Operational sign-off, independent assessment, the deferred 24-hour soak and human release approval remain open. No command here changes release authority. To withdraw this gate, revert the Phase 45 change together with its CI step and tests. There is no data migration.
