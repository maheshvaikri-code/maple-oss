# Phase 44 · Supervised workflow review in Studio

Use this rehearsal to decide whether a team is ready for a supervised pilot. An author submits three versions of the same synthetic ticket workflow. A reviewer independently checks two of them. Only one workflow should run. The third participant, the lab operator, verifies the receipts and closes the session.

## Set up the lab

Use an unprivileged private POSIX account, Python 3.12 with the [Studio prerequisites](../README.md#management-studio) and PostgreSQL 17 tools on PATH. Work from a trusted checkout. Keep both browser profiles on the same isolated host. Use an empty private directory on a local filesystem outside the checkout for decision evidence.

~~~sh
archive=$(mktemp -d)
python -m tests.studio_lab --submissions --review-receipts "$archive"
~~~

The launcher prints both loopback URLs and session keys and a separate review key. Keep this terminal private. Give each participant only their URL and session key through an approved channel. Give the reviewer the review key separately. Never put these values in tickets, screenshots, links or reports. The operator can see all keys, so this rehearsal cannot establish independent credential custody. Keep the launcher open.

## Walk through the decisions

1. In separate browser profiles, sign in as author and reviewer. Check the role and workspace under **Workbench → Submissions**. Both queues should start empty.
2. As author, open **Builder**, keep the sample ticket and select **Validate workflow → Prepare for review**. Enter release version **1.0**, choose **Prepare proposal** and record the full SHA-256 digest privately. Select **Submit to lab** once. Close the dialog. Repeat with **2.0** and **3.0**. Share each version and digest independently with the reviewer.
3. In **Submissions**, select **Pending** under **Decision status**. Inspect version 1.0 as author and withdraw it. Return to the queue. Refresh the reviewer queue and check the versions that remain.
4. For each remaining proposal, the reviewer checks the full digest, scope, version, policy and submitted definition before entering the separate review key. Stop on any mismatch. Reject 2.0 and approve 3.0. Only fixed offline handlers are available.
5. Select **All** and refresh both queues. Inspect each result and verify the following expectations.

| Version | Decision | Execution | Receipt action and role |
| --- | --- | --- | --- |
| 1.0 | Withdrawn | None | withdraw · author |
| 2.0 | Rejected | None | reject · reviewer |
| 3.0 | Approved | Completed with classify then review | approve · reviewer |

A receipt proves a recorded decision only. Verify the execution state, run identifier and completed nodes in the live record before closing the lab. Match each private receipt to the digest, scope, policy, action, role and decision time using the [receipt contract](enterprise-30-45.md). Never use a receipt as permission to run work.

## Stop and recovery rules

| What you see | What to do |
| --- | --- |
| No matches | Select All, check the workspace and refresh. A filtered view can hide terminal records. |
| Key refused | Check the separate reviewer key privately. Five invalid attempts lock review for the session. |
| Policy changed | Ask the author to withdraw the pending version. Validate a new version and verify its new digest. |
| Response lost | Return to the queue and inspect the same version. Never repeat a write to learn its outcome. |
| Unresolved decision | Stop. Have the operator reconcile the digest and receipt in private. Even a published receipt can have uncertain directory sync. |
| Approved with failed execution | Record the failure and stop. The decision is consumed. Do not dispatch a replacement. |

~~~mermaid
sequenceDiagram
    participant A as Author
    participant R as Reviewer
    participant Q as Lab queue
    participant E as Receipt directory
    A->>Q: Submit exact proposal
    A->>R: Share digest independently
    R->>Q: Inspect and compare
    R->>Q: Decide once
    Q->>E: Publish decision evidence
    alt Receipt confirmed
        Q->>Q: Complete decision and run only if approved
    else Receipt uncertain
        Q->>Q: Block execution and mark unresolved
    end
    R->>Q: Read current status after response loss
    Q-->>A: Decision and execution on refresh
~~~

## Close and evaluate

Press Enter in the trusted launcher after checking the results. Close both browser profiles. Session authority, drafts and workflow state are disposable. The optional receipt files remain under operator control. Follow the approved retention policy.

For a supervised exercise, record only the build revision, scenario outcome, task duration, whether assistance was needed, observed accessibility barriers, unresolved issues and follow-up owner by role. Stop on a role violation, duplicate effect, missing evidence or an uncertain outcome. Require separate operator and customer acceptance before advancing. A synthetic pass grants no production authority.

## Automated rehearsal

With Node 22 or newer, Chrome and the locked Playwright package installed from apps/maple-web, run from the repository root.

~~~sh
node apps/maple-web/tests/studio-pilot.mjs --ui
~~~

The test owns a disposable lab and temporary receipt directory. It deliberately drops a response after a real decision. Browser-only fixtures cover additional failure states without inducing storage damage. See the [verification record](qa/studio-pilot.md) for coverage and limitations.

When returning from Operations or Control Center to a snapshot view such as Access policy, wait for the workspace refresh. Studio preserves the draft and temporarily hides actions while the snapshot is pending. If the read fails, use Retry and check the draft before continuing. Controls stay unavailable during Retry and manual Access policy refreshes as well. Discard still requires confirmation.
