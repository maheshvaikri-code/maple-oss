# Agent Harness workspace

Use **Build → Agent Harness** in a disposable unified Studio lab to investigate a procurement decision. A version captures the constraints. A run records a plan, the work that changed it and the evidence for independent review. The original [team exercise](agent-harness.md#management-studio) remains available separately on this page.

## Reproduce a decision

1. Start the [unified lab](management-studio.md) and sign in as author and reviewer in separate windows. Use only synthetic text. The operator who owns the lab terminal controls both identities.
2. Save the Procurement definition with the missing quote, three workers, tools enabled, 1,200 USD and ten days. Queue “Compare Atlas, Beacon and Cedar and recommend a supplier.” An existing run always keeps its original version.
3. Advance one turn. Inspect the plan. Pause, leave the page, return, then resume. Run continuously to advance one checkpoint at a time. The browser drives this loop. Closing it leaves the journal available while the lab runs.
4. If you enabled **Review archive lookup** before saving, ask the reviewer to inspect and allow the pending lookup. Continue as author. Refusing the lookup ends the run. Notice how the missing Beacon quote changes the plan. Review the worker events, the local archive receipt, the context limit and the checks. A decision is possible only after evaluation succeeds.
5. On the reviewer port select the same run. Inspect the evidence and recommendation before deciding. Approval makes the files visible to the author. Denial closes the run with output withheld. Neither decision orders anything.
6. Branch the approved run with “Find the fastest supplier. Exclude Atlas.” Compare the new recommendation with the parent. Each branch gets a fresh budget, virtual workspace and review. Replaying the parent never executes work.
7. Save another definition with tools disabled and the missing quote. Run it and confirm the policy prevents the lookup. With the full catalog there is no archive call.

## What the supervisor understands

The local planner parses a constrained English procurement goal. Try `budget $900`, `within 5 days`, `exclude Atlas`, `cheapest` or `fastest`. Cost and delivery constraints can only tighten configured ceilings. Other prose does not add new tools, data sources or capabilities. Check the effective constraints in the plan events. A goal outside the procurement domain still uses this fixture.

| Supplier | Synthetic price | Delivery |
| --- | ---: | ---: |
| Atlas | $1,050 | 5 days |
| Beacon | $850 | 9 days |
| Cedar | $1,150 | 3 days |

Choose **Enter synthetic quotes** to set all three prices (whole USD, 1–100,000) and delivery times (1–30 days). Save a new version and queue another run. For example, change Atlas to $600 and five days and use the cheapest strategy. Earlier runs retain their original evidence.

Balanced scoring minimizes price plus 40 USD per delivery day. The lowest-cost and fastest strategies sort by their respective primary measures. If nothing qualifies, inspect the no-award report. The model and usage rates are deterministic. No provider is contacted and no money is charged.

```mermaid
flowchart TD
  Goal[Goal and saved version] --> Plan[Plan under policy and budget]
  Plan --> Workers[Local quote analysts]
  Workers --> Evidence{Quotes complete?}
  Evidence -->|Missing| Archive[Allowlisted MCP archive]
  Archive --> Rank
  Evidence -->|Yes| Rank[Rank from bounded context]
  Rank --> Eval[Verify report and citations]
  Eval -->|Repairable| Repair[Restore evidence and check again]
  Repair --> Eval
  Eval -->|Passed| Review[Independent review]
  Review -->|Approve| Release[Expose files locally]
  Review -->|Deny| Denied[Withhold files]
```

## Python host

The host authenticates the principal and assigns the role. Keep one private journal per trusted workspace. Never accept a role or path from an untrusted request. This example requires a private POSIX directory, a loopback socket and the fixed local artifact utility.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from maple.agent_harness.workspace import HarnessWorkspace

with TemporaryDirectory() as root:
    host = HarnessWorkspace(Path(root) / "work.sqlite")
    state = host.request("author", {})

    def command(op, **fields):
        intent = dict(op=op, key=str(uuid4()), revision=state["revision"], **fields)
        return host.request("author", intent)

    state = command("save", config=dict(
        name="Procurement", strategy="balanced", dataset="missing_quote",
        maxDays=10, maxCost=1200, workers=3, tokenLimit=4096,
        contextBytes=512, maxSteps=12, tools=True,
    ))
    state = command("submit", name="Procurement", version=1, goal="Compare suppliers")
    uid = state["selected"]
    while state["runs"][0]["status"] == "queued":
        state = command("step", id=uid)
    assert state["runs"][0]["status"] == "review"
    assert not host.request("author", {"op": "replay", "id": uid})["runs"][0]["work"]["files"]
```

## Recovery and boundaries

Studio accepts same-origin authenticated JSON POST requests at `/api/agent-harness` in the unified lab. See the [command and response shapes](plans/harness-151-165.md). Exact retries reuse the entire original intent including key and revision. New intentions require a new key. Refresh after a lost reply and inspect recorded state. A duplicate step cannot charge a second shared work unit. A stale decision must be reviewed again. Held work cannot be retried. Pause and cancellation take effect between turns.

A private SQLite journal can be reopened at its existing path. Closing the entire disposable lab discards its temporary directory. Separate local processes run fixed quote checks. The tool boundary permits the synthetic archive and a fixed byte count. No arbitrary scripts, host filesystem mounts, external connectors, production release or cross-host failover. This local profile does not establish operating-system isolation for untrusted programs. The goal, traces and files remain sensitive to anyone with access to the private lab account.

## Implementation and verification

| Phase | What to inspect |
| --- | --- |
| 151 | Save and select immutable versions in the Studio supervisor. |
| 152 | Inspect the goal constraints in the procurement plan. |
| 153 | Compare the plan with and without a missing quote. |
| 154 | Inspect supplier checks delegated in bounded batches. |
| 155 | Open the released virtual files and compare their citations. |
| 156 | Check the local archive MCP receipt and the fixed byte-count utility. |
| 157 | Reduce the context to 128 bytes and watch citation repair. |
| 158 | Change the strategy, token ceiling and turn limit. Inspect the resulting usage. |
| 159 | Require archive permission and a separate final review. |
| 160 | Step, pause, resume or cancel a queued run. |
| 161 | Follow checkpoint events in two sessions. Updates arrive per turn with periodic refresh, without token streaming. |
| 162 | Inspect the decision, citation, report and byte-count checks. |
| 163 | Replay a saved run or branch an approved one. A branch recomputes from its pinned definition. |
| 164 | Verify separate local worker processes and correlated replies in the runtime tests. |
| 165 | Run the two-role browser workflow and [qualification checks](qa/harness-151-165.md). |

The journal holds up to 128 saved versions and 256 runs. Use the run ID for replay beyond the recent history list. A fresh unified lab starts with 32 shared units. Each claimed turn reserves one unit, including when storing the outcome fails. The trusted host supplies the quota and role. Reopening a standalone Python journal does not restore an in-memory Studio quota.

![Reviewer inspecting checks before release](qa/harness-review-dark.png)
![Author inspecting an approved run](qa/harness-released-light.png)
